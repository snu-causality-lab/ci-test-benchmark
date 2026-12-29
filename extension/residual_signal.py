"""Estimate the residual covariance signal on fixed single-condition PC queries."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from extension import common_hsic as study
from extension.common_hsic import ng
from extension.summarize_networks import require, digest

SEED, BATCHES, SIZE, WIDTHS = 29122651, 8, 131072, (8, 64)
BASE = ng.layers.ROOT / "results/common-hsic"


def moments(x, y, b):
    require(b >= 4 and len(x) == len(y) and len(x) % b == 0, "invalid matched blocks")
    u, v = x.reshape(-1, b), y.reshape(-1, b)
    u = u - u.mean(axis=1, keepdims=True)
    v = v - v.mean(axis=1, keepdims=True)
    xy = (u*v).mean(axis=1)
    product = (u*u).mean(axis=1) * (v*v).mean(axis=1)
    second = (b*b-2*b+3) * np.mean((u*v)**2) - (2*b-3)*np.mean(product + 2*xy**2)
    return b*xy.mean()/(b-1), b*second/((b-1)*(b-2)*(b-3))


def score(m):
    mean, moment = m[..., 0], m[..., 1]
    require(np.all(moment > mean**2), "undefined residual signal")
    return 16*mean/np.sqrt(moment - mean**2)


def gaussian(arcs, p, queries):
    transform = np.eye(p)
    for a, b, weight in arcs:
        transform[b] += weight*transform[a]
    cov = transform @ transform.T
    ref = []
    for x, y, z in queries:
        sub = cov[np.ix_([x, y, z], [x, y, z])]
        cond = sub[:2, :2] - np.outer(sub[:2, 2], sub[:2, 2])/sub[2, 2]
        c = cond[0, 1]
        ref.append(16*c/np.sqrt(cond[0, 0]*cond[1, 1] + c*c))
    return ref


def selection(raw, index):
    receipt = json.loads((BASE/"summary.json").read_text())
    require(study.source() == receipt["source"] and digest(study.MANIFEST) == receipt["manifest"]
            and ng.PLAN["n"] == 256 and digest(BASE/"trials.csv") == receipt["tables"]["trials.csv"],
            "changed inputs")
    tasks = [(i, t) for i, t in study.schedule() if t["split"] == "evaluation"
             and t["method"] == "gcm_krr" and t["model"] == "curved"]
    require(len(tasks) == 48 and 0 <= index < 48, "invalid graph")
    shard, task = tasks[index]
    arcs, data, _ = ng.population(task)
    with gzip.open(raw/f"{shard:04d}.json.gz") as f:
        record = json.load(f)
    require(all(record[k] == v for k, v in task.items()) and record["arcs"] == list(map(list, arcs))
            and record["data_sha256"] == ng.data_digest(data) and record["source"] == receipt["source"]
            and record["manifest"] == receipt["manifest"], "wrong graph")
    row, = [r for r in record["searches"] if r["alpha"] == .1 and r["status"] == "ok"]
    true = {tuple(sorted((a, b))) for a, b, _ in arcs}
    sep = {(a, b): z for a, b, z in row["separators"]}
    seen = defaultdict(list)
    for a, b, z, p in row["trace"]:
        if (a, b) in true and len(z) == 1:
            seen[a, b].append((z[0], p))
    selected = []
    for (a, b), tests in sorted(seen.items()):
        lost = len(sep.get((a, b), [])) == 1
        k = len(tests)-1 if lost else 0
        z, p = tests[k]
        require(all(prob <= .1 for _, prob in tests[:-1]) and (tests[-1][1] > .1) == lost
                and (not lost or sep[a, b] == [z]), "stopping query mismatch")
        selected.append(dict(graph=task["graph_id"], density=task["density"], x=a, y=b, z=z,
                             group="removed" if lost else "survived", prior_queries=k, p=p))
    with (BASE/"trials.csv").open() as f:
        trial, = [r for r in csv.DictReader(f) if int(r["graph_id"]) == task["graph_id"]
                  and r["model"] == "curved" and r["method"] == "gcm_krr" and float(r["alpha"]) == .1]
    require(sum(r["group"] == "removed" for r in selected) == int(trial["lost_at_1"]),
            "wrong selection")
    return task, arcs, selected


def simulate(task, arcs, selected):
    q = [(r["x"], r["y"], r["z"]) for r in selected]
    result = np.empty((BATCHES, 2, len(WIDTHS), len(q), 2))
    for n in range(BATCHES):
        rng = np.random.default_rng([SEED, task["graph_id"], n])
        noise = rng.standard_normal((task["nodes"], SIZE))
        for model in range(2):
            data = noise.copy()
            for a, b, w in arcs:
                x = data[a]
                data[b] += w*(x if model else np.sin(1.6*x) + .7*(np.cos(x)-np.exp(-.5)))
            for z in sorted({t[2] for t in q}):
                order = data[z].argsort()
                for j, (x, y, cond) in enumerate(q):
                    if cond == z:
                        u, v = data[x, order], data[y, order]
                        for k, width in enumerate(WIDTHS):
                            result[n, model, k, j] = moments(u, v, width)
    est = score(result.mean(axis=0))
    se = score(result).std(axis=0, ddof=1)/np.sqrt(BATCHES)
    ref = gaussian(arcs, task["nodes"], q)
    for j, row in enumerate(selected):
        row.update(gaussian_exact=ref[j])
        for k, width in enumerate(WIDTHS):
            row.update({f"signal_{width}": est[0, k, j], f"mcse_{width}": se[0, k, j],
                        f"gaussian_{width}": est[1, k, j]})
    return selected


def run(raw, work, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and ng.version("numpy") == ng.PINS["numpy"],
            "check CPU affinity and numpy version")
    selected = simulate(*selection(raw, index))
    work.mkdir(exist_ok=True, parents=True)
    with (work/f"{index:02d}.json").open("x") as f:
        json.dump(dict(source=digest(Path(__file__)), rows=selected), f, allow_nan=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    run(args.raw, args.work, args.index)
