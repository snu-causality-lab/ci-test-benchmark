"""Inspect warning categories for the first query of each order in each large RCoT search."""
import argparse
from collections import Counter
import json
from pathlib import Path
import warnings

import numpy as np

from extension import large_rcot as study
from extension.large_rcot import ng, settings
from extension.large_rcot_summary import archive
from extension.summarize_networks import digest, require


def probe(raw):
    receipt = json.loads((study.PRIOR.parent/"large-rcot/summary.json").read_bytes())
    require(receipt["archive_sha256"] == digest(raw) and receipt["source"] == study.source(),
            "different RCoT archive or code")
    counts, categories, logs = Counter(), Counter(), Counter()
    unique = set()

    def transfer(read, emit, **kwargs):
        for i, task in enumerate(study.schedule()):
            record = archive.graph_payload(read(f"large-rcot/{i:04d}.json.gz"), i)
            _, x = study.size.population(task)
            g = task["graph_id"]
            require(ng.data_digest(x) == record["data_sha256"], "changed sample")
            for entry in record["searches"]:
                method, search = entry["method"], entry["search"]
                seen = set()
                logs["searches"] += 1
                logs["recorded_warnings"] += search["warning_count"]
                for a, b, z, p in search["trace"]:
                    if not z or len(z) in seen:
                        continue
                    seen.add(len(z))
                    key = (ng.PLAN["seed"], g, settings.adapter(method), a, b, tuple(z))
                    rng = np.random.default_rng(settings.seed_for(*key))
                    with warnings.catch_warnings(record=True) as notices:
                        warnings.simplefilter("always")
                        expected = settings.evaluate(method, x[:, a].copy(), x[:, b].copy(), x[:, z], rng)
                    require(abs(p-expected) <= 1e-7 and (p <= search["alpha"]) == (expected <= search["alpha"]),
                            "changed p-value or decision")
                    unique.add((method, key))
                    counts[len(notices)] += 1
                    categories.update(n.category.__name__ for n in notices)
    archive.verify_archive(raw, transfer)
    require(logs["searches"] == 192 and sum(counts.values()) > 0, "no paired checks")
    print(json.dumps(dict(**logs, calls=sum(counts.values()), distinct_queries=len(unique),
                          warnings_per_call=counts, categories=categories), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    probe(**vars(parser.parse_args()))
