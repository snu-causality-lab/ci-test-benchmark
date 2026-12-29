"""Paired collider recovery on identical held-out skeletons and thresholds."""

import argparse
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean, median

import numpy as np

from ci_benchmark.graph import _colliders
from extension import collider_rules as study
from extension.summarize_networks import digest, require


def rates(truth, declared):
    tp = len(truth & declared)
    return tp, len(declared), 2*tp / (len(truth) + len(declared))


def trial(original, raw, spec):
    i, task, checksum, alpha = spec
    name = f"{i:04d}.json.gz"
    require(digest(original / name) == checksum, "changed skeleton archive")
    with gzip.open(original / name, "rt") as f:
        before = json.load(f)
    with gzip.open(raw / name, "rt") as f:
        after = json.load(f)
    require(after["original"] == checksum and after["manifest"] == digest(study.MANIFEST)
            and after["source"] == digest(Path(study.__file__)) and after["alpha"] == alpha
            and after["shard"] == i, "changed orientation experiment")
    search, = [s for s in before["searches"] if s["alpha"] == alpha]
    edges = {(a, b) for a, b, _ in before["arcs"]}
    truth = _colliders({tuple(sorted(e)) for e in edges}, edges=edges)
    initial = set(map(tuple, search["colliders"]))
    triples, queries = study.schedule_queries(search["edges"])
    trace = after["trace"]
    require([(a, b, tuple(z)) for a, b, z, _ in trace] == queries, "missing candidate")
    result = dict(graph_id=task["graph_id"], density=task["density"], model=task["model"], method=task["method"],
                  alpha=alpha, status=after["status"], true=len(truth), triples=len(triples),
                  queries=len(trace), extra=after["extra"], cpu_s=after["cpu_s"], wall_s=after["wall_s"],
                  rss_mib=after["rss_mib"], warnings=after["warning_count"])
    majority, first = set(), set()
    result.update(ambiguous=None, no_separator=None)
    if after["status"] == "ok":
        require(all(0 <= p <= 1 for *_, p in trace), "missing vote")
        # Descriptive comparison. Hold the candidate pool fixed and vary only the rule.
        banks = {}
        for a, b, z, p in trace:
            if p > alpha:
                banks.setdefault((a, b), z)
        first = {(a, v, b) for a, v, b in triples if (a, b) in banks and v not in banks[a, b]}
        majority = set(map(tuple, after["colliders"]))
        result.update(ambiguous=len(after["ambiguous"]), no_separator=sum((a, b) not in banks for a, _, b in triples))
    for label, found in (("original", initial), ("final_first", first), ("majority", majority)):
        tp, declared, score = rates(truth, found)
        result.update({label + "_tp": tp, label + "_declared": declared, label + "_f1": score})
    return result


def summarize(rows, indices):
    require(len(rows) == study.PLAN["pairs"] and len({r["graph_id"] for r in rows}) == len(rows),
            "incomplete evaluation graph pairs")
    valid = [r for r in rows if r["status"] == "ok"]
    out = dict(model=rows[0]["model"], method=rows[0]["method"], alpha=rows[0]["alpha"],
               graphs=len(rows), complete=len(valid), extra=sum(r["extra"] for r in rows),
               median_extra_s=median(r["wall_s"] for r in rows), triples=sum(r["triples"] for r in valid),
               ambiguous=sum(r["ambiguous"] for r in valid), no_separator=sum(r["no_separator"] for r in valid))
    scores = {}
    for label in ("original", "final_first", "majority"):
        scores[label] = np.array([r[label + "_f1"] for r in rows])
        positives = sum(r[label + "_declared"] for r in rows)
        tp = sum(r[label + "_tp"] for r in rows)
        out.update({label + "_f1": fmean(scores[label]), label + "_precision": tp/positives if positives else None,
                    label + "_recall": tp/sum(r["true"] for r in rows)})
    for label in ("original", "final_first"):
        diff = scores["majority"] - scores[label]
        lo, hi = np.quantile(diff[indices].mean(axis=1), [.025, .975])
        col = "majority_minus_" + label
        out.update({col: fmean(diff), col + "_lo": lo, col + "_hi": hi})
    return out


def run(original, raw, out):
    require(not out.exists(), "choose a fresh destination")
    specs = study.inputs()
    require(len(list(raw.glob("*.json.gz"))) == len(specs), "unexpected orientation files")
    groups = defaultdict(list)
    rows = [trial(original, raw, spec) for spec in specs]
    for r in rows:
        groups[r["model"], r["method"]].append(r)
    rng = np.random.default_rng(study.PLAN["seed"])
    n = study.PLAN["pairs"] // 2
    idx = np.hstack([base + rng.integers(n, size=(study.PLAN["bootstrap"], n)) for base in (0, n)])
    ids = [r["graph_id"] for r in rows if (r["model"], r["method"]) == next(iter(groups))]
    for data in groups.values():
        require([r["graph_id"] for r in data] == ids and
                [r["density"] for r in data] == ["sparse"]*n + ["dense"]*n, "pairing changed")
    tables = {"scores.csv": [summarize(group, idx) for group in groups.values()], "trials.csv": rows}
    out.mkdir(parents=True)
    hashes = {}
    for name, records in tables.items():
        with (out / name).open("x", newline="") as f:
            writer = csv.DictWriter(f, list(records[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        hashes[name] = digest(out / name)
    ordered = sha256(b"".join(bytes.fromhex(digest(raw / f"{i:04d}.json.gz")) for i, *_ in specs))
    record = dict(ordered_sha256=ordered.hexdigest(), manifest=digest(study.MANIFEST), source=digest(Path(study.__file__)),
                  summary=digest(Path(__file__)), tables=hashes, orientations=len(rows),
                  extra=sum(r["extra"] for r in rows), failures=sum(r["status"] != "ok" for r in rows))
    (out / "summary.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("original", "raw", "output"):
        cli.add_argument(arg, type=Path)
    opts = cli.parse_args()
    run(opts.original, opts.raw, opts.output)
