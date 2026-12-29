"""Fit the original marginal HSIC baseline on the larger training samples."""
import argparse
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np

from extension import hsic_lower, size_graph as size
from extension.size_graph import ng, base
from extension.summarize_networks import digest, require


PLAN = base.ROOT/"docs/large-hsic-plan.md"
GRID = hsic_lower.grid(hsic_lower.HSIC)
TEST = base.GRID["marginal"]
PAIRS = list(combinations(range(20), 2))


def schedule():
    size.schedule()
    tasks = [dict(**t, omega=1.6, n=1024) for t in ng.schedule() if t["method"] == TEST
             and t["model"] == "curved" and t["split"] == "training"]
    require(len(tasks) == len({t["graph_id"] for t in tasks}) == 24 and len(GRID) == 17,
            "unexpected training or threshold count")
    return tasks


def metadata(task, data):
    return dict(task=task, source=size.source(), plan=digest(PLAN), worker=digest(Path(__file__)),
                versions=ng.PINS, python=ng.platform.python_version(), data=ng.data_digest(data),
                prefix=ng.data_digest(data[:256]))


def marginal(data, gid, pair):
    i, j = pair
    rng = np.random.default_rng(ng.seed_for(ng.PLAN["seed"], gid, TEST, i, j, ()))
    p = float(ng.run(TEST, data[:, i].copy(), data[:, j].copy(), data[:, :0], rng))
    require(0 <= p <= 1, "invalid marginal test")
    return p


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "requires pinned runtime and one logical CPU")
    tasks = schedule()
    require(0 <= index < len(tasks), "unexpected training index")
    task = tasks[index]
    _, data = size.population(task)
    record = metadata(task, data)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        p = [marginal(data, task["graph_id"], pair) for pair in PAIRS]
        record.update(cpu_s=process_time()-cpu, wall_s=perf_counter()-start, rss_mib=ng.peak_rss_mib(),
                      warnings=len(notices), values=p)
    require(record["data"] == ng.data_digest(data), "modified data")
    raw.mkdir(parents=True, exist_ok=True)
    with (raw/f"{index:04d}.json").open("x") as f:
        json.dump(record, f, separators=(",", ":"), allow_nan=False)
    print(index, len(p), record["warnings"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("index", type=int)
    run(**vars(p.parse_args()))
