"""Fill the missing training queries and evaluation edges for the ten-setting comparison."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from extension import graph_settings as settings
from extension.graph_settings import base, ng, prior
from extension.summarize_networks import digest, require

DESIGN = base.ROOT/"docs/graph-selector-plan.md"
NEW = (*prior.PLAN["methods"], *settings.CONFIGS)
OMEGAS = (.4, 1.6)


def source():
    return sha256((settings.source()+digest(DESIGN)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    settings.schedule()
    tasks = [{k: v for k, v in t.items() if k != "method"} for t in prior.queries.schedule()
             if t["method"] == prior.PLAN["additional_reference"] and t["omega"] in OMEGAS]
    require(len(tasks) == len({(t["graph_id"], t["omega"]) for t in tasks}) == 144
            and sum(t["split"] == "training" for t in tasks) == 48
            and len(set(NEW)) == 8, "different selection design")
    return tasks


def order(task):
    rng = np.random.default_rng(settings.seed_for("graph-selector", task["graph_id"], task["omega"]))
    return [NEW[i] for i in rng.permutation(len(NEW))]


def questions(task, arcs):
    parents = [set() for _ in range(task["nodes"])]
    for a, b, _ in arcs:
        parents[b].add(a)
    for a, b, z, null in prior.queries.questions(task["nodes"], arcs, task["graph_id"]):
        if not null or task["split"] == "training":
            yield (a, b, z, tuple(sorted(parents[a] & parents[b]))), null


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid index")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists(), "existing trials")
    task = tasks[index]
    gid = task["graph_id"]
    arcs, data = base.population(task)
    bank = list(questions(task, arcs))
    record = dict(shard=index, **task, data_sha256=ng.data_digest(data), source=source(),
                  versions=ng.PINS, python=ng.platform.python_version(), settings=[])
    for method in order(task):
        call = settings.fixed if method in settings.CONFIGS else prior.call
        rows = [dict(call(data, gid, q, method), null=null) for q, null in bank]
        require(ng.data_digest(data) == record["data_sha256"], "input mutation")
        record["settings"].append(dict(method=method, calls=rows))
        print(index, method, len(rows), sum(r["status"] != "ok" for r in rows), flush=True)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
