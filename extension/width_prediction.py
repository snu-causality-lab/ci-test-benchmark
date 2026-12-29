"""Evaluate a fixed KCI width prediction on one fresh sine DAG per worker."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from extension import common_hsic as hsic, sensitivity
from extension.common_hsic import ng
from extension.summarize_networks import digest, require


DESIGN = ng.layers.ROOT/"docs/width-prediction-plan.md"
PLAN = dict(ng.PLAN, seed=2026123019, training_per_density=0)
BOOTSTRAP_SEED = 2026123020
ALPHA, OMEGA = .05, 1.6
METHODS = ("empirical", "median_z")


def source():
    files = (Path(__file__), DESIGN, ng.MANIFEST, hsic.MANIFEST)
    return sha256((hsic.source()+sensitivity.source_id()+"".join(map(digest, files))).encode()).hexdigest()


def schedule():
    tasks = [dict(graph_id=g, **t) for g, t in enumerate(ng.layers.schedule(PLAN))]
    require(digest(ng.MANIFEST) == hsic.PLAN["sha256"] and PLAN["seed"] not in (ng.PLAN["seed"], 2026123008)
            and PLAN["nodes"] == [20] and PLAN["n"] == 256 and PLAN["depth"] == 3
            and PLAN["queries_per_search"] == 25000 and PLAN["paired_resamples"] == 4000
            and len(tasks) == 48 and all(t["split"] == "evaluation" for t in tasks)
            and [t["density"] for t in tasks] == ["sparse"]*24 + ["dense"]*24,
            "changed prediction samples")
    require(hsic.PLAN["marginal"] == sensitivity.NATIVE["empirical"] == "kci_causal_learn"
            and ng.PINS["causal-learn"] == "0.1.4.8" and ALPHA == .05 and OMEGA == 1.6
            and METHODS == ("empirical", "median_z"), "changed prediction settings")
    return tasks


def population(task):
    require(task in schedule(), "invalid prediction task")
    gid = task["graph_id"]
    arcs, _, _ = ng.layers.population(PLAN, gid, task)
    graph, noise = np.random.SeedSequence([PLAN["seed"], gid]).spawn(2)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    data = np.random.default_rng(noise).standard_normal((PLAN["n"], task["nodes"]))[:, np.argsort(labels)]
    for i, j, weight in arcs:
        x = data[:, i]
        data[:, j] += weight*(np.sin(OMEGA*x) + .7*(np.cos(x) - np.exp(-.5)))
    return arcs, data


def test_query(method, x, y, z, rng):
    require(method in METHODS, "unknown width")
    if z.shape[1] == 0 or method == "empirical":
        return ng.run(hsic.PLAN["marginal"], x, y, z, rng)
    return sensitivity.manual_kci(x, y, z, "median_z")


def order(gid):
    rng = np.random.default_rng(ng.seed_for("width-prediction", PLAN["seed"], gid))
    return [METHODS[i] for i in rng.permutation(2)]


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong CPU, threads or environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid prediction index")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists() and not path.is_symlink(), "refuse to overwrite")
    arcs, data = population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  script=digest(Path(__file__)), design=digest(DESIGN), versions=ng.PINS,
                  python=ng.platform.python_version(), omega=OMEGA, seed=PLAN["seed"], settings=[])
    for method in order(index):
        result = ng.search(data, method, index, ALPHA, test=test_query)
        require(ng.data_digest(data) == record["data_sha256"], "input mutation")
        record["settings"].append(dict(method=method, search=result))
        print(index, method, result["status"], len(result["trace"]), flush=True)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
