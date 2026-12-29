"""Repeat PC-Stable on larger, nested samples of the original weighted graphs."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import frequency as base
from extension.frequency import hsic, ng
from extension.summarize_networks import digest, require


MANIFEST = base.ROOT / "suites/size-graph.json"
DESIGN = base.ROOT / "docs/size-graph-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())


def source():
    return sha256((base.source() + digest(MANIFEST) + digest(DESIGN) + digest(Path(__file__))).encode()).hexdigest()


def schedule():
    require(PLAN["base"] == base.MANIFEST.name and digest(base.MANIFEST) == PLAN["sha256"]
            and PLAN["prefix"] == ng.PLAN["n"] == 256 and PLAN["n"] == 1024
            and PLAN["omega"] == [.4, 1.6] and PLAN["alpha"] == [.05, .10]
            and PLAN["split"] == "evaluation", "wrong size comparison")
    tasks = []
    for task in base.schedule():
        if task["split"] == PLAN["split"] and task["omega"] in PLAN["omega"]:
            for a in task.pop("thresholds"):
                if a in PLAN["alpha"]:
                    tasks.append(dict(**task, n=PLAN["n"], alpha=a))
    require(len(tasks) == 384, "incomplete size comparison")
    # Preserve the original randomized order within cost strata. Start longer tasks first.
    return sorted(tasks, key=lambda t: (t["method"] != base.GRID["marginal"], t["density"], -t["alpha"]))


def population(task):
    arcs, small = base.population(task)
    graph, noise, _ = np.random.SeedSequence([ng.PLAN["seed"], task["graph_id"]]).spawn(3)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    data = np.random.default_rng(noise).standard_normal((task["n"], task["nodes"]))[:, np.argsort(labels)]
    for a, b, w in arcs:
        x = data[:, a]
        data[:, b] += w * (np.sin(task["omega"]*x) + .7*(np.cos(x) - np.exp(-.5)))
    require(np.array_equal(data[:PLAN["prefix"]], small), "original observations changed")
    return arcs, data


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and the recorded environment required")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid task")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json.gz"
    require(not path.exists(), "existing search")
    arcs, data = population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  prefix_sha256=ng.data_digest(data[:PLAN["prefix"]]), manifest=digest(MANIFEST),
                  versions=ng.PINS, python=ng.platform.python_version())
    print(index, task, flush=True)
    record["search"] = hsic.search(data, task["method"], task["graph_id"], task["alpha"])
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))
    r = record["search"]
    print(index, r["status"], len(r["trace"]), r["cpu_s"], r["wall_s"], r["rss_mib"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
