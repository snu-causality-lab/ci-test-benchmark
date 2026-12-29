"""Run ten PC-Stable searches on one fixed training graph and mechanism."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from extension import frequency, monotone_graph as mono
from extension.monotone_graph import METHODS, ng, prior, settings
from extension.summarize_networks import digest, require


DESIGN = frequency.ROOT/"docs/pilot-search-plan.md"
ALPHA = .05
OMEGA = {"sine_0.4": .4, "sine_1.6": 1.6}
MECHANISMS = (*OMEGA, "tanh")


def source():
    return sha256((mono.source()+frequency.source()+digest(DESIGN)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    graphs = mono.schedule()
    require(ALPHA == mono.ALPHA == .05 and mono.PLAN["seed"] == 2026123008
            and ng.PLAN["seed"] == 92820261229 and digest(ng.MANIFEST) == frequency.GRID["sha256"]
            and frequency.GRID["omega"] == [.4, .8, 1.6] and METHODS == mono.METHODS
            and graphs == [dict(graph_id=g, **r) for g, r in enumerate(ng.layers.schedule(ng.PLAN))],
            "changed graph design or settings")
    tasks = [dict(**t, mechanism=mech) for mech in MECHANISMS for t in graphs if t["split"] == "training"]
    require(len(tasks) == 72 and {t["graph_id"] for t in tasks} == {*range(12), *range(36, 48)},
            "incorrect training split")
    return tasks


def stream(task):
    g = task["graph_id"]
    return mono.stream(g) if task["mechanism"] == "tanh" else g


def population(task):
    require(task in schedule(), "expected an original training graph")
    if task["mechanism"] == "tanh":
        return mono.population(task)
    return frequency.population(dict(task, model="curved", omega=OMEGA[task["mechanism"]]))


def order(task):
    rng = np.random.default_rng(settings.seed_for("pilot-search", task["mechanism"], task["graph_id"]))
    return [METHODS[i] for i in rng.permutation(len(METHODS))]


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong CPU, threads or environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid pilot task")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists() and not path.is_symlink(), "refuse to overwrite")
    gid = stream(task)
    arcs, data = population(task)
    require(data.shape == (256, 20) and np.isfinite(data).all(), "invalid pilot data")
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  script=digest(Path(__file__)), design=digest(DESIGN), versions=ng.PINS,
                  python=ng.platform.python_version(), stream=gid, fold_seed=prior.cv.fold_seed(gid), settings=[])
    for method in order(task):
        search = mono.search(data, gid, method)
        require(search["alpha"] == ALPHA and ng.data_digest(data) == record["data_sha256"],
                "threshold or input changed")
        record["settings"].append(dict(method=method, search=search))
        print(index, method, search["status"], len(search["trace"]), flush=True)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
