"""Pair RCoT at two feature counts with the published 1,024-row graph searches."""
import argparse
import csv
import gzip
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from extension import graph_settings as settings, size_graph as size
from extension.size_graph import base, hsic, ng
from extension.summarize_networks import digest, require


DESIGN = base.ROOT/"docs/large-rcot-plan.md"
PRIOR = base.ROOT/"results/frequency/size"
REFERENCE = "901a776bc2955d3408f5bef85cf057fe8f76fe22d2f5b279dd60b55eb90ac1e9"
METHODS = ("rcot_25", "rcot_100")
ALPHAS = (.05, .10)
OMEGA = 1.6


def source():
    files = (DESIGN, Path(__file__), ng.MANIFEST, hsic.MANIFEST, Path(settings.__file__))
    return sha256((size.source()+"".join(map(digest, files))).encode()).hexdigest()


def schedule():
    pin = json.loads((PRIOR/"summary.json").read_bytes())
    require(pin["archive_sha256"] == REFERENCE and pin["source"] == size.source()
            and pin["tables"]["trials.csv"] == digest(PRIOR/"trials.csv")
            and pin["manifest"] == digest(size.MANIFEST), "changed large graph reference")
    require(tuple(size.PLAN["alpha"]) == ALPHAS and size.PLAN["n"] == 1024 and ng.PLAN["depth"] == 3
            and ng.PLAN["queries_per_search"] == 25000 and ng.PLAN["paired_resamples"] == 4000
            and all(m in settings.CONFIGS and settings.adapter(m) == "rcot_causal_learn" for m in METHODS),
            "changed settings")
    tasks = [{k: v for k, v in t.items() if k not in ("method", "alpha")} for t in size.schedule()
             if t["omega"] == OMEGA and t["alpha"] == ALPHAS[0] and t["method"] == hsic.PLAN["marginal"]]
    require(len(tasks) == len({t["graph_id"] for t in tasks}) == 48
            and all(t["split"] == "evaluation" for t in tasks), "unpaired graphs")
    return sorted(tasks, key=lambda t: t["graph_id"])


def order(gid):
    runs = list(product(METHODS, ALPHAS))
    np.random.default_rng(settings.seed_for("large-rcot", gid)).shuffle(runs)
    return runs


def sample(task, data):
    full, prefix = ng.data_digest(data), ng.data_digest(data[:size.PLAN["prefix"]])
    with (PRIOR/"trials.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if int(r["graph_id"]) == task["graph_id"]
                and float(r["omega"]) == OMEGA and int(r["n"]) == task["n"]]
    require(len(rows) == 4 and all((r["data_sha256"], r["prefix_sha256"]) == (full, prefix) for r in rows),
            "different large observations or prefix")
    return full, prefix


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong CPU, threads or packages")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid task")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists(), "existing trial")
    task = tasks[index]
    gid = task["graph_id"]
    arcs, data = size.population(task)
    full, prefix = sample(task, data)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=full, prefix_sha256=prefix,
                  source=source(), design=digest(DESIGN), versions=ng.PINS, python=ng.platform.python_version(),
                  searches=[])
    for method, alpha in order(gid):
        search = settings.search(data, gid, alpha, method)
        require(ng.data_digest(data) == full, "input mutation")
        record["searches"].append(dict(method=method, search=search))
        print(index, gid, method, alpha, search["status"], len(search["trace"]), search["cpu_s"], flush=True)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("index", type=int)
    run(**vars(p.parse_args()))
