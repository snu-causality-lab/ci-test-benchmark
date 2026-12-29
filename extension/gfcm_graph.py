"""Run the pinned GFCM implementation on the 48 curved evaluation DAGs."""

import argparse
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import platform

from ci_benchmark.gfcm_adapter import GFCM_REVISION
from extension import nonlinear_graphs as ng
from extension.summarize_networks import digest, require

MANIFEST = ng.layers.ROOT / "suites/gfcm-graph.json"
PLAN = json.loads(MANIFEST.read_bytes())
BASE = ng.PLAN


def source():
    return sha256((ng.source() + digest(Path(__file__))).encode()).hexdigest()


def schedule():
    require(digest(ng.MANIFEST) == PLAN["base_sha256"] and PLAN["revision"] == GFCM_REVISION
            and PLAN["alpha"] == .10 and PLAN["method"] == "gfcm_author"
            and PLAN["paired_resamples"] == BASE["paired_resamples"], "changed study")
    tasks = [(i, dict(task, method=PLAN["method"])) for i, task in enumerate(ng.schedule())
             if task["method"] == "kci_causal_learn" and task["model"] == PLAN["model"]
             and task["split"] == PLAN["split"]]
    require(len(tasks) == 48, "wrong evaluation set")
    return tasks


def execute(raw, index):
    require(len(os.sched_getaffinity(0)) == 1, "one logical CPU required")
    require(all(ng.version(k) == v for k, v in ng.PINS.items()), "wrong environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "bad task index")
    i, task = tasks[index]
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{i:04d}.json.gz"
    require(not path.exists(), "choose a fresh output")
    arcs, data, _ = ng.population(task)
    row = dict(shard=i, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
               manifest=digest(MANIFEST), versions=ng.PINS, python=platform.python_version())
    row["searches"] = [ng.search(data, task["method"], task["graph_id"], PLAN["alpha"])]
    with gzip.open(path, "xt", compresslevel=6) as stream:
        json.dump(row, stream, allow_nan=False, separators=(",", ":"))
    print(i, digest(path), row["searches"][0]["status"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
