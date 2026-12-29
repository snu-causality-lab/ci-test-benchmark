"""Evaluate two more CI configurations on the graph-defined null queries."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.runner import peak_rss_mib
from extension import balanced_graph as balanced, gcm_cv as cv, graph_queries as queries
from extension.graph_queries import base, ng
from extension.summarize_networks import digest, require

MANIFEST = base.ROOT/"suites/graph-nulls.json"
DESIGN = base.ROOT/"docs/graph-nulls-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())
KCI, GCM = PLAN["methods"]


def source():
    files = (MANIFEST, DESIGN, Path(__file__))
    return sha256((queries.source()+balanced.source()+cv.source()+"".join(map(digest, files))).encode()).hexdigest()


def schedule():
    balanced.schedule()
    cv.schedule()
    for name, path, module in (("query", "frequency/queries", queries), ("balanced", "frequency/balanced", balanced),
                               ("cv", "paired-grid/cv", cv)):
        report = json.loads((base.ROOT/"results"/path/"summary.json").read_bytes())
        require(digest(module.MANIFEST) == PLAN[name+"_manifest"] == report["manifest"]
                and report["source"] == module.source(), "source or design changed")
        if name != "cv":
            require(PLAN[name+"_archive"] == report["archive_sha256"], "reference changed")
    require(all(PLAN[k] == queries.PLAN[k] for k in ("n", "alpha", "omega", "bootstrap"))
            and PLAN["paired_reference"] + [PLAN["additional_reference"]] == queries.PLAN["methods"]
            and KCI == balanced.PLAN["method"] and GCM == "gcm_cv"
            and PLAN["split"] == "evaluation" and PLAN["orders"] == [1, 2, 3], "changed comparison")
    tasks = [{k: v for k, v in t.items() if k != "method"} for t in queries.schedule()
             if t["split"] == PLAN["split"] and t["method"] == PLAN["additional_reference"]]
    require(len(tasks) == len({(t["graph_id"], t["omega"]) for t in tasks}) == 144, "missing graph")
    return tasks


def nulls(task, arcs):
    parents = [set() for _ in range(task["nodes"])]
    for i, j, _ in arcs:
        parents[j].add(i)
    for a, b, z, is_null in queries.questions(task["nodes"], arcs, task["graph_id"]):
        if is_null:
            common = parents[a] & parents[b]
            require(common.issubset(z), "open common cause in a null query")
            yield a, b, z, tuple(sorted(common))


def call(data, gid, question, method):
    a, b, z, common = question
    inputs = data[:, a].copy(), data[:, b].copy(), data[:, z]
    require(method in PLAN["methods"], "unknown configuration")
    choice = None
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        t, c = perf_counter(), process_time()
        try:
            if method == KCI:
                p = balanced.test_query(method, *inputs, None)
            else:
                p, choice, _ = cv.evaluate(*inputs, gid)
            p = float(p)
            if not 0 <= p <= 1:
                raise FloatingPointError("bad p-value")
            status = "ok"
        except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            status, p, choice = type(exc).__name__, None, None
            require(status in queries.ERRORS, "unrecognized failure")
        wall, cpu = perf_counter() - t, process_time() - c
    return dict(a=a, b=b, z=z, common=common, method=method, status=status, p=p, choice=choice,
                wall_s=wall, cpu_s=cpu, warnings=len(notices), peak_mib=peak_rss_mib())


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and recorded packages required")
    tasks = schedule()
    require(0 <= index < len(tasks), "unknown index")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json"
    require(not path.exists(), "existing shard")
    arcs, data = base.population(task)
    fingerprint = ng.data_digest(data)
    gid = task["graph_id"]
    rows = [call(data, gid, q, m) for q in nulls(task, arcs) for m in PLAN["methods"]]
    require(ng.data_digest(data) == fingerprint, "input mutation")
    record = dict(shard=index, **task, source=source(), data_sha256=fingerprint, versions=ng.PINS,
                  fold_seed=cv.fold_seed(gid), rows=rows)
    with path.open("x") as f:
        json.dump(record, f, allow_nan=False)
    print(index, task, len(rows), digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
