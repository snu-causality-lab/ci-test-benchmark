"""Run external mixed-CI designs and a same-statistic conditional randomization check."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import time

import numpy as np

from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, installed_versions, seed_for, source_digest
from .replay_data import SOURCE_SHA256, draw
from .replay_statistics import ORACLE_METHODS, feature_seed, oracle_call


SPLITS = ("reference", "null", "alternative")
FIELDS = (
    "case", "split", "replicate", "method", "data_sha256", "status", "detail", "wall_s",
    "pvalue", "native_pvalue", "statistic", "resamples", "exceedances", "resample_median",
)


def workload(suite, mode, index):
    if mode == "native":
        case = suite["cases"][index]
        return case, [(split, i) for split in SPLITS for i in range(suite["replicates"][case["source"]][split])]
    case, = [case for case in suite["cases"] if case["id"] == suite["oracle"]["case"]]
    records = [(split, i) for split in SPLITS[1:] for i in range(suite["replicates"][case["source"]][split])]
    size = suite["oracle"]["chunk_size"]
    if not 0 <= index * size < len(records):
        raise ValueError("oracle chunk index is outside the frozen workload")
    return case, records[index * size:(index + 1) * size]


def replay_rows(suite, mode, case, records):
    methods = suite["methods"][case["source"]] if mode == "native" else ORACLE_METHODS
    for split, replicate in records:
        query = draw(suite, case, split, replicate)
        digest = data_digest(query.x, query.y, query.z)
        order_seed = seed_for("replay-order", suite["seed"], case["id"], split, replicate)
        for method in np.random.default_rng(order_seed).permutation(methods):
            seed = feature_seed(suite, case, split, replicate, method)
            started = time.perf_counter()
            try:
                if mode == "native":
                    values = {"pvalue": run(method, query.x, query.y, query.z,
                                            np.random.default_rng(seed), column_types=query.types)}
                else:
                    draw_seed = seed_for("replay-crt", suite["seed"], case["id"], split, replicate)
                    values = oracle_call(method, query, seed, draw_seed, suite["oracle"]["draws"])
                status, detail = "ok", ""
            except Exception as error:
                values, status = {}, "error"
                detail = f"{type(error).__name__}: {error}"[:300]
            yield dict(case=case["id"], split=split, replicate=replicate, method=method,
                       data_sha256=digest, status=status, detail=detail,
                       wall_s=time.perf_counter() - started, **values)


def code_digest():
    digest = sha256(source_digest().encode())
    for filename in ("mixed_replay.py", "replay_data.py", "replay_statistics.py"):
        path = Path(__file__).with_name(filename)
        digest.update(path.name.encode())
        digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def execute(manifest, output, mode, index):
    if index < 0:
        raise ValueError("negative shard index")
    manifest_bytes = manifest.read_bytes()
    suite = json.loads(manifest_bytes)
    case, records = workload(suite, mode, index)
    output.mkdir(parents=True, exist_ok=True)
    final = output / f"{mode}-{index:03d}.csv"
    scratch = final.with_suffix(".partial")
    with scratch.open("x", newline="") as stream:
        if final.exists() or final.with_suffix(".json").exists():
            raise FileExistsError(final)
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(replay_rows(suite, mode, case, records))
    metadata = {
        "manifest_sha256": sha256(manifest_bytes).hexdigest(), "code_sha256": code_digest(),
        "author_source_sha256": SOURCE_SHA256, "dagsampler": version("dagsampler"), "networkx": version("networkx"),
        "backend_versions": installed_versions(), "host": platform.node(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)), "job": os.environ.get("SLURM_JOB_ID"),
        "raw_sha256": sha256(scratch.read_bytes()).hexdigest(),
    }
    with final.with_suffix(".json").open("x") as stream:
        json.dump(metadata, stream, indent=2)
    scratch.rename(final)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=("native", "oracle"))
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.manifest, args.output, args.mode, args.index)


if __name__ == "__main__":
    main()
