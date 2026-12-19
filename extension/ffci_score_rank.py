"""Compare FFCI native p-value and raw-statistic ranks on the GFCM CC replay."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from math import isfinite
import os
from pathlib import Path

import numpy as np

from ci_benchmark.ffci_adapter import TETRAD_SHA256
from ci_benchmark.metrics import reference_ranks, wilson, write_table
from ci_benchmark.runner import data_digest, installed_versions
from .mixed_replay import code_digest, workload
from .replay_data import SOURCE_SHA256, draw
from .replay_statistics import feature_seed, score


def previous_calls(path, expected, case, schedule, method):
    receipt_bytes = path.with_suffix(".json").read_bytes()
    receipt = json.loads(receipt_bytes)
    raw_digest = sha256(path.read_bytes()).hexdigest()
    if receipt["raw_sha256"] != raw_digest or any(receipt[k] != v for k, v in expected.items()):
        raise ValueError("archived native shard differs in source, manifest, runtime, or checksum")
    previous = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["method"] != method:
                continue
            key = row["split"], int(row["replicate"])
            if row["case"] != case or row["status"] != "ok" or key in previous:
                raise ValueError(f"unexpected archived native call: {key}")
            previous[key] = row
    if previous.keys() != set(schedule) or len({r["data_sha256"] for r in previous.values()}) != len(schedule):
        raise ValueError("archived schedule is incomplete or contains reused inputs")
    return previous, raw_digest, sha256(receipt_bytes).hexdigest()


def compare_ranks(reference, evaluation):
    """Both ranks include the evaluated draw and count ties against rejection."""
    ref_p, ref_score = np.asarray(reference, dtype=float).T
    test_p, test_score = np.asarray(evaluation, dtype=float).T
    return {
        "native_pvalue_rank": reference_ranks(ref_p, test_p),
        "raw_statistic_rank": reference_ranks(-ref_score, -test_score),
    }


def capture(suite, case, schedule, method, previous):
    for split, replicate in schedule:
        query = draw(suite, case, split, replicate)
        recorded = previous[split, replicate]
        digest = data_digest(query.x, query.y, query.z)
        if digest != recorded["data_sha256"]:
            raise ValueError(f"dataset hash mismatch: {split}/{replicate}")
        seed = feature_seed(suite, case, split, replicate, method)
        row = dict(split=split, replicate=replicate, data_sha256=digest)
        try:
            statistic, pvalue = score(method, query, seed)
            if not isfinite(statistic) or pvalue != float(recorded["pvalue"]):
                raise ValueError("nonfinite statistic or native p-value mismatch")
        except Exception as error:
            yield dict(row, status="error", detail=f"{type(error).__name__}: {error}")
        else:
            yield dict(row, status="ok", detail="", native_pvalue=pvalue, statistic=statistic)


def summarize(rows, alpha):
    references = [(r["native_pvalue"], r["statistic"]) for r in rows if r["split"] == "reference"]
    for split in ("null", "alternative"):
        evaluation = [(r["native_pvalue"], r["statistic"]) for r in rows if r["split"] == split]
        for name, pvalues in compare_ranks(references, evaluation).items():
            rejected, total = int(np.count_nonzero(pvalues <= alpha)), len(pvalues)
            lower, upper = wilson(rejected, total)
            yield dict(split=split, calibration=name, reference=len(references), alpha=alpha,
                       attempted=total, completed=total, rejected=rejected,
                       rejection_rate=rejected / total, wilson_low=lower, wilson_high=upper)


def run(manifest, archived_raw, output):
    manifest_bytes = manifest.read_bytes()
    config = json.loads(manifest_bytes)
    replay = manifest.with_name(config["replay_manifest"]).read_bytes()
    suite = json.loads(replay)
    method = config["method"]
    index, = [i for i, spec in enumerate(suite["cases"]) if spec["id"] == config["case"]]
    case, schedule = workload(suite, "native", index)
    if method != "ffci_tetrad" or method not in suite["methods"][case["source"]]:
        raise ValueError("expected the FFCI configuration of the original replay")
    affinity = sorted(os.sched_getaffinity(0))
    if len(affinity) != 1:
        raise ValueError("run the statistic replay on one logical CPU")
    scope = {
        "manifest_sha256": sha256(replay).hexdigest(),
        "code_sha256": code_digest(),
        "author_source_sha256": SOURCE_SHA256,
        "backend_versions": installed_versions(),
        "dagsampler": version("dagsampler"),
        "networkx": version("networkx"),
    }
    previous, archived_digest, archived_receipt = previous_calls(
        archived_raw, scope, case["id"], schedule, method,
    )
    output.mkdir(parents=True, exist_ok=False)
    raw = output / "scores.csv"
    fields = ("split", "replicate", "data_sha256", "status", "detail", "native_pvalue", "statistic")
    rows = []
    with raw.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in capture(suite, case, schedule, method, previous):
            rows.append(row)
            writer.writerow(row)
    completed = sum(r["status"] == "ok" for r in rows)
    if completed != len(schedule):
        raise ValueError(f"only {completed}/{len(schedule)} paired calls succeeded; see {raw}")

    summary = output / "summary"
    summary.mkdir()
    write_table(summary / "metrics.csv", list(summarize(rows, suite["alpha"])))
    receipt = {
        "frozen_manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "original_replay": scope,
        "rank_runner_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "archived_native_sha256": archived_digest,
        "archived_native_receipt_sha256": archived_receipt,
        "raw_scores_sha256": sha256(raw.read_bytes()).hexdigest(),
        "tetrad_jar_sha256": TETRAD_SHA256,
        "attempted": len(schedule),
        "paired_exact": completed,
        "cpu_affinity": affinity,
        "slurm_job": os.environ.get("SLURM_JOB_ID"),
        "native_pvalue_zeros": {
            split: sum(r["split"] == split and r["native_pvalue"] == 0 for r in rows)
            for split in ("reference", "null", "alternative")
        },
    }
    (summary / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archived_native", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.manifest, args.archived_native, args.output)


if __name__ == "__main__":
    main()
