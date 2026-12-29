"""Collect fixed conditional questions on the DAGs in the frequency experiment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.graph import _d_separated, pc_stable
from ci_benchmark.runner import peak_rss_mib, seed_for
from extension import frequency_fisher as fisher
from extension.frequency_fisher import base, ng
from extension.summarize_networks import digest, require

MANIFEST = base.ROOT/"suites/graph-queries.json"
DESIGN = base.ROOT/"docs/graph-queries-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())
ERRORS = ("ArithmeticError", "FloatingPointError", "LinAlgError", "ZeroDivisionError", "OverflowError",
          "RuntimeError", "ValueError")


def source():
    return sha256((fisher.source()+digest(DESIGN)+digest(MANIFEST)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    root = base.ROOT/"results/frequency"
    for name, directory, manifest in (("frequency", root, base.MANIFEST), ("fisher", root/"fisher", fisher.MANIFEST)):
        receipt = json.loads((directory/"summary.json").read_bytes())
        require(digest(manifest) == PLAN[name+"_manifest"] == receipt["manifest"]
                and digest(directory/"trials.csv") == PLAN[name+"_trials"] == receipt["tables"]["trials.csv"]
                and PLAN[name+"_archive"] == receipt["archive_sha256"], "changed reference")
    require(ng.PLAN["nodes"] == [PLAN["nodes"]] and PLAN["n"] == ng.PLAN["n"]
            and PLAN["depth"] == ng.PLAN["depth"] and PLAN["omega"] == base.GRID["omega"]
            and PLAN["alpha"] == .05 and PLAN["methods"] == [*base.GRID["methods"], fisher.METHOD]
            and PLAN["bootstrap"] == ng.PLAN["paired_resamples"], "different graph comparison")
    tasks = [dict(**meta, model="curved", graph_id=g, method=m, omega=w)
             for g, meta in enumerate(ng.layers.schedule(ng.PLAN))
             for w in PLAN["omega"] for m in PLAN["methods"]]
    require(len(tasks) == 648, "missing tasks")
    np.random.default_rng(PLAN["schedule_seed"]).shuffle(tasks)
    return tasks


def questions(nodes, arcs, graph_id):
    """Use graph structure only. Each direct edge receives one order-matched control set."""
    edges = {(a, b) for a, b, _ in arcs}
    skeleton = {tuple(sorted(edge)) for edge in edges}
    separate = ng.layers.d_separation(nodes, edges)
    oracle = pc_stable(nodes, lambda i, j, z: float(separate(i, j, z)), PLAN["alpha"], PLAN["depth"])
    require(oracle.skeleton == skeleton, "population search missed the generating skeleton")
    nulls = [(a, b, z, True) for (a, b), z in sorted(oracle.sepsets.items()) if z]
    require(nulls and skeleton, "both classes required")
    rng = np.random.default_rng([PLAN["query_seed"], graph_id])
    queries = nulls.copy()
    for a, b in sorted(skeleton):
        order = len(nulls[rng.integers(len(nulls))][2])
        pool = [v for v in range(nodes) if v not in (a, b)]
        z = tuple(sorted(map(int, rng.choice(pool, size=order, replace=False))))
        queries.append((a, b, z, False))
    for a, b, z, null in queries:
        require(separate(a, b, z) == _d_separated(edges, a, b, z) == null, "query label mismatch")
    return queries


def call(data, method, graph_id, query):
    a, b, z, null = query
    rng = np.random.default_rng(seed_for(ng.PLAN["seed"], graph_id, method, a, b, z))
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        t, c = perf_counter(), process_time()
        try:
            p = float(ng.run(method, data[:, a].copy(), data[:, b].copy(), data[:, z], rng))
            if not 0 <= p <= 1:
                raise FloatingPointError("invalid p-value")
            status = "ok"
        except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            p, status = None, type(exc).__name__
            require(status in ERRORS, "unrecognized failure")
        wall, cpu = perf_counter() - t, process_time() - c
    return dict(a=a, b=b, z=z, null=null, status=status, p=p, wall_s=wall, cpu_s=cpu,
                warnings=len(notices), peak_mib=peak_rss_mib())


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and recorded Python packages required")
    tasks = schedule()
    require(0 <= index < len(tasks), "unknown task")
    task = tasks[index]
    raw.mkdir(exist_ok=True, parents=True)
    path = raw/f"{index:04d}.json"
    require(not path.exists(), "existing shard")
    arcs, data = base.population(task)
    checksum = ng.data_digest(data)
    bank = questions(task["nodes"], arcs, task["graph_id"])
    rows = [call(data, task["method"], task["graph_id"], q) for q in bank]
    require(checksum == ng.data_digest(data), "input mutation")
    record = dict(shard=index, **task, source=source(), data_sha256=checksum, versions=ng.PINS, rows=rows)
    with path.open("x") as f:
        json.dump(record, f, allow_nan=False)
    print(index, task, len(rows), digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
