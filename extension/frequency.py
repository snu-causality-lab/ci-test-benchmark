"""Run paired PC-Stable searches over sine frequencies and significance thresholds."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import common_hsic as hsic
from extension.common_hsic import ng
from extension.summarize_networks import digest, require

ROOT = ng.layers.ROOT
PLAN = ROOT / "docs/frequency-plan.md"
MANIFEST = ROOT / "suites/frequency.json"
GRID = json.loads(MANIFEST.read_text())


def source():
    return sha256((hsic.source()+digest(PLAN)+digest(MANIFEST)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    require(ng.MANIFEST.name == GRID["base"] and digest(ng.MANIFEST) == GRID["sha256"]
            and GRID["omega"] == [.4, .8, 1.6] and GRID["methods"] == ["kci_causal_learn", "gcm_krr"]
            and GRID["alpha"] == ng.PLAN["alphas"] + [.2, .3, .5] and GRID["bootstrap"] == 4000
            and GRID["marginal"] == hsic.PLAN["marginal"], "invalid schedule")
    jobs = []
    for task in ng.schedule():
        if task["model"] == "curved" and task["method"] in GRID["methods"]:
            groups = [[1, 5], [0, 4], [2, 3]] if task["method"] == GRID["marginal"] else [range(6)]
            for w in GRID["omega"]:
                for g in groups:
                    jobs.append(dict(**task, omega=w, thresholds=[GRID["alpha"][i] for i in g]))
    require(len(jobs) == 864, "wrong shard count")
    np.random.default_rng(GRID["schedule_seed"]).shuffle(jobs)
    return jobs


def population(task):
    arcs, original, _ = ng.population(task)
    graph, noise, _ = np.random.SeedSequence([ng.PLAN["seed"], task["graph_id"]]).spawn(3)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    data = np.random.default_rng(noise).standard_normal(original.shape)[:, np.argsort(labels)]
    for a, b, w in arcs:
        x = data[:, a]
        data[:, b] += w * (np.sin(task["omega"]*x) + .7*(np.cos(x) - np.exp(-.5)))
    if task["omega"] == 1.6:
        require(np.array_equal(data, original), "failed to recover original samples")
    return arcs, data


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and the recorded environment required")
    jobs = schedule()
    require(0 <= index < len(jobs), "invalid task")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json.gz"
    require(not path.exists(), "existing search")
    task = jobs[index]
    arcs, data = population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  manifest=digest(MANIFEST), versions=ng.PINS, python=ng.platform.python_version())
    with ng.multiprocessing.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
        record["searches"] = [pool.apply(hsic.search, (data, task["method"], task["graph_id"], a))
                              for a in task["thresholds"]]
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))
    print(index, task["graph_id"], task["omega"], task["method"],
          [(r["alpha"], r["status"], len(r["trace"])) for r in record["searches"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    run(args.raw, args.index)
