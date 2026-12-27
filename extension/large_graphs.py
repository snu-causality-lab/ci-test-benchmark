"""Generate paired layered DAGs and run independent PC-Stable searches."""

import argparse
import gzip
from hashlib import sha256
from itertools import combinations
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
from time import perf_counter, process_time

import numpy as np
import scipy
from scipy.special import expit, gammaincc, ndtri, xlogy
from scipy.stats import rankdata

from ci_benchmark.graph import _colliders, _d_separated, _monotone_observation, pc_stable
from ci_benchmark.runner import data_digest, peak_rss_mib
from extension.summarize_networks import digest, require


ROOT = Path(__file__).resolve().parents[1]


def source_hash():
    paths = sorted((ROOT / "ci_benchmark").glob("*.py"))
    paths += [Path(__file__).resolve(), ROOT / "extension/summarize_networks.py"]
    return sha256("".join(f"{p.name} {digest(p)}\n" for p in paths).encode()).hexdigest()


def schedule(plan):
    for nodes in plan["nodes"]:
        for density in plan["density"]:
            for split in ("training", "evaluation"):
                for rep in range(plan[f"{split}_per_density"]):
                    yield dict(nodes=nodes, density=density, split=split, rep=rep)


def population(plan, shard, meta):
    """All samples for a shard share the same DAG and edge weights."""
    graph_seed, gaussian, binary = np.random.SeedSequence([plan["seed"], shard]).spawn(3)
    rng = np.random.default_rng(graph_seed)
    p, n, layers = meta["nodes"], plan["n"], plan["layers"]
    width = p // layers
    require(layers >= 3 and p % layers == 0 and width >= 3, "invalid layered DAG width")
    labels = rng.permutation(p).tolist()
    arcs = set()
    for layer in range(layers - 1):
        left, right = rng.permutation(width), rng.permutation(width)
        for shift in rng.choice(width, 3, replace=False):
            for j in range(width):
                a = layer * width + int(left[j])
                b = (layer + 1) * width + int(right[(j + shift) % width])
                if rng.random() < plan["density"][meta["density"]] and a != 0 and b != 2 * width:
                    arcs.add((a, b))
    # Two conditioning variables cannot block all three parallel paths.
    for mid in range(width, width + 3):
        arcs.update(((0, mid), (mid, 2 * width)))
    incoming = [[] for _ in range(p)]
    weights = []
    for a, b in sorted(arcs):
        weight = float(rng.uniform(*plan["edge_weight_range"]) * rng.choice((-1, 1)))
        incoming[b].append((a, weight))
        weights.append((labels[a], labels[b], weight))
    normal = np.random.default_rng(gaussian).standard_normal((n, p))
    uniform = np.random.default_rng(binary).random((n, p))
    bits = np.zeros((n, p), dtype=np.int64)
    for j, parents in enumerate(incoming):
        logits = np.zeros(n)
        for i, w in parents:
            normal[:, j] += w * normal[:, i]
            logits += w * (2 * bits[:, i] - 1)
        bits[:, j] = uniform[:, j] < expit(plan["binary_logit_multiplier"] * logits)
    normal = normal[:, np.argsort(labels)]
    samples = {"gaussian": normal, "monotone": _monotone_observation(normal),
               "binary": bits[:, np.argsort(labels)]}
    return weights, samples, tuple(sorted((labels[0], labels[2 * width])))


def d_separation(nodes, edges):
    """Bayes-ball traversal, with independent ancestor-moral checks in the oracle."""
    parents, children = [[set() for i in range(nodes)] for _ in range(2)]
    for i, j in edges:
        children[i].add(j)
        parents[j].add(i)

    def separate(i, j, z):
        ancestors, queue = set(z), list(z)
        while queue:
            new = parents[queue.pop()] - ancestors
            queue.extend(new)
            ancestors.update(new)
        reached, stack = set(), [(i, True)]
        while stack:
            v, up = state = stack.pop()
            if v == j:
                return False
            if state in reached:
                continue
            reached.add(state)
            if (up and v not in z) or (not up and v in ancestors):
                stack.extend((a, True) for a in parents[v])
            if v not in z:
                stack.extend((a, False) for a in children[v])
        return True
    return separate


def oracles(plan, nodes, edges, motif):
    skeleton = {tuple(sorted(e)) for e in edges}
    # Construct true v-structures directly from the parent pairs of each node.
    colliders = {(i, v, j) for v in range(nodes)
                 for i, j in combinations(sorted(a for a, b in edges if b == v), 2)
                 if (i, j) not in skeleton}
    require(colliders == _colliders(skeleton, edges=edges), "true collider mismatch")
    separate = d_separation(nodes, edges)
    results = []
    for depth in plan["max_orders"]:
        counts = [0] * (depth + 1)

        def test(i, j, z):
            answer = separate(i, j, z)
            if counts[len(z)] < 3:
                require(answer == _d_separated(edges, i, j, z), "oracle disagreement")
            counts[len(z)] += 1
            return float(answer)

        search = pc_stable(nodes, test, plan["alpha"], depth)
        inferred = _colliders(search.skeleton, sepsets=search.sepsets)
        require(skeleton <= search.skeleton and (motif in search.skeleton) == (depth < 3),
                "wrong oracle skeleton or parallel-path separator")
        if depth >= 3:
            require(skeleton == search.skeleton and inferred == colliders,
                    "full oracle does not reproduce generating DAG skeleton and unshielded colliders")
        results.append(dict(depth=depth, extra_edges=len(search.skeleton - skeleton),
                            missing_colliders=len(colliders - inferred), extra_colliders=len(inferred - colliders),
                            queries=sum(counts)))
    return skeleton, colliders, results


def binary_pvalue(data, i, j, z, pearson):
    # Binary columns are exactly 0/1. Combine X and Y in the low two bits.
    code = data[:, i] * 2 + data[:, j]
    for shift, k in enumerate(z, 2):
        code += data[:, k] << shift
    tables = np.bincount(code, minlength=4 << len(z)).reshape(-1, 2, 2).astype(float)
    margins = tables.sum(axis=1, keepdims=True) * tables.sum(axis=2, keepdims=True)
    mask = np.all(margins > 0, axis=(1, 2))
    if not np.any(mask):
        return 1.
    observed = tables[mask]
    expected = margins[mask] / observed.sum(axis=(1, 2), keepdims=True)
    stat = ((observed - expected)**2 / expected).sum() if pearson else (
        2 * xlogy(observed, observed / expected).sum())
    return float(gammaincc(len(observed) / 2, max(0., stat) / 2))


def normal_scores(data):
    return ndtri((rankdata(data, axis=0) - .5) / len(data))


def ci_function(data, method):
    if method in ("pearson_stratified", "g2_stratified_asymptotic"):
        require(np.isin(data, (0, 1)).all(), "binary inputs expected")
        return lambda i, j, z: binary_pvalue(data, i, j, z, method == "pearson_stratified")
    require(method in ("fisher_z", "normal_score_fisher_z", "gcm_linear"), "unknown CI test")
    if method == "normal_score_fisher_z":
        data = normal_scores(data)
    x = data - data.mean(axis=0)
    gram = x.T @ x
    n = len(data)

    def test(i, j, z):
        if method == "gcm_linear":
            residuals = x[:, [i, j]]
            if z:
                beta = np.linalg.solve(gram[np.ix_(z, z)], gram[np.ix_(z, [i, j])])
                residuals -= x[:, z] @ beta
            products = residuals[:, 0] * residuals[:, 1]
            sd = products.std()
            if sd <= 0:
                raise ArithmeticError("constant product")
            return math.erfc(math.sqrt(n / 2) * abs(products.mean()) / sd)
        if z:
            idx = (i, j, *z)
            precision = np.linalg.inv(gram[np.ix_(idx, idx)])
            rho = abs(precision[0, 1]) / math.sqrt(precision[0, 0] * precision[1, 1])
        else:
            rho = abs(gram[i, j]) / math.sqrt(gram[i, i] * gram[j, j])
        return 0. if rho >= 1 else math.erfc(math.sqrt((n - len(z) - 3) / 2) * math.atanh(rho))
    return test


class QueryLimit(Exception):
    pass


def search(plan, data, method, depth):
    pvalues = []
    start, cpu = perf_counter(), process_time()
    outcome = {}
    try:
        test = ci_function(data, method)

        def record(i, j, z):
            if len(pvalues) >= plan["queries_per_search"]:
                raise QueryLimit
            value = test(i, j, z)
            if not 0 <= value <= 1:
                raise ArithmeticError("invalid p-value")
            pvalues.append(value)
            return value

        result = pc_stable(data.shape[1], record, plan["alpha"], depth)
        triples = _colliders(result.skeleton, sepsets=result.sepsets)
    except (QueryLimit, ArithmeticError, np.linalg.LinAlgError) as e:
        outcome["status"] = type(e).__name__
    else:
        outcome["status"] = "ok"
    outcome.update(wall_s=perf_counter() - start, cpu_s=process_time() - cpu, rss_mib=peak_rss_mib(),
                   method=method, depth=depth, pvalues=pvalues)
    if outcome["status"] == "ok":
        outcome.update(edges=sorted(result.skeleton), colliders=sorted(triples),
                       separators=[[i, j, z] for (i, j), z in result.sepsets.items()],
                       queries_by_order=result.calls_by_order)
    return outcome


def requested(plan):
    for model, methods in plan["models"].items():
        for method in methods:
            for depth in plan["max_orders"]:
                yield model, method, depth


def run(manifest, raw, shard):
    if hasattr(os, "sched_getaffinity"):
        require(len(os.sched_getaffinity(0)) == 1, "bind the process tree to one logical CPU")
    plan = json.loads(manifest.read_text())
    grid = list(schedule(plan))
    require(0 <= shard < len(grid), "invalid shard index")
    meta = grid[shard]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{shard:03d}.json.gz"
    require(not path.exists(), "refuse to overwrite a shard")
    weights, samples, motif = population(plan, shard, meta)
    _, _, oracle = oracles(plan, meta["nodes"], {(i, j) for i, j, _ in weights}, motif)
    trials = []
    # A new child for each search keeps one search's RSS out of later high-water marks.
    # Stream trials to disk before forking the next child to avoid inheriting old traces.
    header = dict(meta=meta, shard=shard, weights=weights, oracle=oracle,
                  data={k: data_digest(x) for k, x in samples.items()},
                  source_sha256=source_hash(), manifest_sha256=digest(manifest),
                  host=platform.node(), python=platform.python_version(), numpy=np.__version__,
                  scipy=scipy.__version__)
    with gzip.open(path, "xt", compresslevel=2) as output:
        print(json.dumps(header, allow_nan=False), file=output)
        with multiprocessing.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for model, method, depth in requested(plan):
                row = pool.apply(search, (plan, samples[model], method, depth))
                row["model"] = model
                print(json.dumps(row, allow_nan=False), file=output)
                trials.append(row["status"])
                del row
    print(shard, meta, trials, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    runner = commands.add_parser("run")
    summary = commands.add_parser("summarize")
    for cmd in (runner, summary):
        cmd.add_argument("manifest", type=Path)
        cmd.add_argument("raw", type=Path)
    runner.add_argument("shard", type=int)
    summary.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.action == "run":
        run(args.manifest, args.raw, args.shard)
    else:
        from extension.large_graphs_summary import summarize
        summarize(args.manifest, args.raw, args.destination)
