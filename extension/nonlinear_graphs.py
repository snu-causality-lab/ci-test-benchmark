"""Paired PC-Stable comparisons with nonlinear structural equations."""

import argparse
import gzip
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.graph import pc_stable, _colliders
from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import large_graphs as layers
from extension.summarize_networks import digest, require


MANIFEST = layers.ROOT / "suites/nonlinear-graphs.json"
PLAN = json.loads(MANIFEST.read_text())
PINS = {"causal-learn": "0.1.4.8", "momentchi2": "0.1.8", "numpy": "1.26.4", "scipy": "1.12.0"}


def source():
    return sha256((layers.source_hash() + digest(Path(__file__))).encode()).hexdigest()


def schedule():
    for graph_id, meta in enumerate(layers.schedule(PLAN)):
        for model in PLAN["models"]:
            for method in PLAN["methods"]:
                yield dict(graph_id=graph_id, **meta, model=model, method=method)


def population(task):
    gid = task["graph_id"]
    arcs, samples, motif = layers.population(PLAN, gid, task)
    require(task["model"] in PLAN["models"], "Unknown structural equation")
    if task["model"] == "linear":
        return arcs, samples["gaussian"], motif
    # Reuse the innovation matrix before structural propagation and label permutation.
    graph, noise, _ = np.random.SeedSequence([PLAN["seed"], gid]).spawn(3)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    data = np.random.default_rng(noise).standard_normal((PLAN["n"], task["nodes"]))[:, np.argsort(labels)]
    for a, b, weight in arcs:  # arcs are ordered by the unpermuted source vertex
        x = data[:, a]
        data[:, b] += weight * (np.sin(1.6*x) + .7*(np.cos(x) - np.exp(-.5)))
    return arcs, data, motif


class Limit(Exception):
    pass


def search(data, method, gid, alpha, *, test=run, limit=PLAN["queries_per_search"]):
    trace = []
    result = dict(alpha=alpha, trace=trace)
    wall, cpu = perf_counter(), process_time()
    if method == "normal_score_fisher_z":
        data = layers.normal_scores(data)
    adapter = "fisher_z" if method == "normal_score_fisher_z" else method

    def query(i, j, z):
        trace.append([i, j, list(z), None])
        if len(trace) > limit:
            raise Limit
        rng = np.random.default_rng(seed_for(PLAN["seed"], gid, method, i, j, z))
        p = float(test(adapter, data[:, i].copy(), data[:, j].copy(), data[:, z], rng))
        if not 0 <= p <= 1:
            raise ArithmeticError("invalid p-value")
        trace[-1][-1] = p
        return p

    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        try:
            pc = pc_stable(data.shape[1], query, alpha, PLAN["depth"])
        except Limit:
            result["status"] = "QueryLimit"
        except (ImportError, MemoryError):
            raise
        except Exception as exc:
            require(trace and trace[-1][-1] is None, "Failure outside a CI query")
            result.update(status="method_error", error=type(exc).__name__)
        else:
            result.update(status="ok", edges=sorted(pc.skeleton),
                          separators=[[i, j, z] for (i, j), z in pc.sepsets.items()],
                          colliders=sorted(_colliders(pc.skeleton, sepsets=pc.sepsets)),
                          queries_by_order=pc.calls_by_order)
    result.update(wall_s=perf_counter()-wall, cpu_s=process_time()-cpu,
                  rss_mib=peak_rss_mib(), warning_count=len(notices))
    return result


def run_shard(directory, shard):
    require(len(os.sched_getaffinity(0)) == 1, "one logical CPU required")
    require(all(version(k) == v for k, v in PINS.items()), "backend mismatch")
    tasks = list(schedule())
    require(0 <= shard < len(tasks), "invalid shard")
    task = tasks[shard]
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{shard:04d}.json.gz"
    require(not path.exists(), "refuse to overwrite")
    arcs, data, _ = population(task)
    header = dict(shard=shard, **task, arcs=arcs, data_sha256=data_digest(data), source=source(),
                  manifest=digest(MANIFEST), versions=PINS, python=platform.python_version())
    with multiprocessing.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
        rows = [pool.apply(search, (data, task["method"], task["graph_id"], alpha)) for alpha in PLAN["alphas"]]
    with gzip.open(path, "xt", compresslevel=6) as stream:
        json.dump(dict(header, searches=rows), stream, allow_nan=False, separators=(",", ":"))
    print(shard, digest(path), [s["status"] for s in rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("shard", type=int)
    args = parser.parse_args()
    run_shard(args.raw, args.shard)
