"""Retain each fitted skeleton and reconsider its unshielded triples."""

import argparse
from collections import defaultdict
import csv
import gzip
from importlib.metadata import version
from itertools import combinations
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np

from extension import nonlinear_graphs as ng
from extension.summarize_networks import digest, require


ROOT = ng.MANIFEST.parent.parent
MANIFEST = ROOT / "suites/collider-rules.json"
PLAN = json.loads(MANIFEST.read_bytes())
PRIOR = ROOT / "results/nonlinear-graphs"


def inputs():
    def read(name):
        path = PRIOR / f"{name}.csv"
        require(digest(path) == PLAN[name + "_sha256"], "archive table changed")
        with path.open() as f:
            return list(csv.DictReader(f))
    sources = {int(r["shard"]): r["sha256"] for r in read("shards")}
    choices = {(r["model"], r["method"]): float(r["alpha"]) for r in read("selection")}
    return [(i, t, sources[i], choices[t["model"], t["method"]])
            for i, t in enumerate(ng.schedule()) if t["split"] == "evaluation"]


def schedule_queries(edges):
    neighbors = defaultdict(set)
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    triples = {(a, v, b) for v, adjacent in neighbors.items()
               for a, b in combinations(sorted(adjacent), 2) if b not in neighbors[a]}
    queries = set()
    for a, b in {(a, b) for a, _, b in triples}:
        for endpoint in (a, b):
            for d in range(PLAN["depth"] + 1):
                queries.update((a, b, z) for z in combinations(sorted(neighbors[endpoint]), d))
    return triples, sorted(queries, key=lambda t: (t[0], t[1], len(t[2]), t[2]))


def vote(triples, trace, alpha):
    banks = defaultdict(list)
    for a, b, z, p in trace:
        if p > alpha:
            banks[a, b].append(z)
    yes, uncertain = [], []
    for a, v, b in sorted(triples):
        seps = banks[a, b]
        count = 2 * sum(v in z for z in seps)
        if count == len(seps):
            uncertain.append((a, v, b))
        elif count < len(seps):
            yes.append((a, v, b))
    return yes, uncertain


def execute(original, output, index):
    require(len(os.sched_getaffinity(0)) == 1, "one logical CPU required")
    require(all(version(k) == v for k, v in ng.PINS.items()), "backend mismatch")
    shard, task, checksum, alpha = inputs()[index]
    name = f"{shard:04d}.json.gz"
    require(digest(original / name) == checksum and not (output / name).exists(), "invalid input/output")
    with gzip.open(original / name, "rt") as f:
        prior = json.load(f)
    gid, method = task["graph_id"], task["method"]
    arcs, data, _ = ng.population(task)
    require(prior["data_sha256"] == ng.data_digest(data) and prior["source"] == ng.source(),
            "incompatible data or CI implementation")
    search, = [r for r in prior["searches"] if r["alpha"] == alpha]
    require(search["status"] == "ok", "missing original search")
    cache = {(i, j, tuple(z)): p for i, j, z, p in search["trace"]}
    triples, queries = schedule_queries(search["edges"])
    trace, extra, status = [], 0, "ok"
    adapter = method
    if method == "normal_score_fisher_z":
        data = ng.layers.normal_scores(data)
        adapter = "fisher_z"
    start, cpu = perf_counter(), process_time()
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        for i, j, z in queries:
            p = cache.get((i, j, z))
            if p is None:
                extra += 1
                rng = np.random.default_rng(ng.seed_for(ng.PLAN["seed"], gid, method, i, j, z))
                try:
                    p = float(ng.run(adapter, data[:, i].copy(), data[:, j].copy(), data[:, z], rng))
                    require(0 <= p <= 1, "invalid p")
                except (ValueError, ArithmeticError, np.linalg.LinAlgError):
                    p, status = None, "method_error"
            trace.append([i, j, z, p])
    colliders, ambiguous = vote(triples, trace, alpha) if status == "ok" else ([], [])
    payload = dict(shard=shard, graph_id=gid, method=method, model=task["model"], alpha=alpha,
                   original=checksum, source=digest(Path(__file__)), manifest=digest(MANIFEST),
                   status=status, extra=extra, trace=trace, colliders=colliders, ambiguous=ambiguous,
                   cpu_s=process_time()-cpu, wall_s=perf_counter()-start,
                   rss_mib=ng.peak_rss_mib(), warning_count=len(notices))
    output.mkdir(exist_ok=True, parents=True)
    with gzip.open(output / name, "xt") as f:
        json.dump(payload, f, allow_nan=False, separators=(",", ":"))
    print(index, shard, status, extra)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("original", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("index", type=int)
    args = cli.parse_args()
    execute(args.original, args.output, args.index)
