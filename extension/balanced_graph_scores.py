"""Compare KCI configurations and kernel ridge GCM on the same evaluation graphs."""
from itertools import product

import numpy as np

from extension import balanced_graph as study, size_graph_scores as prior
from extension.summarize_networks import require


EMPIRICAL, GCM = prior.METHODS
BALANCED = study.PLAN["method"]
METHODS = (BALANCED, EMPIRICAL, GCM)
PAIRS = ((BALANCED, GCM), (BALANCED, EMPIRICAL), (EMPIRICAL, GCM))


def index_trials(archived, new):
    index = prior.index_trials(archived)
    expected = {(n, w, a, BALANCED, g) for n, w, a, m, g in index if m == EMPIRICAL}
    for r in new:
        key = tuple(r[k] for k in ("n", "omega", "alpha", "method", "graph_id"))
        require(key in expected, "duplicate or unexpected balanced search")
        expected.remove(key)
        n, w, a, _, g = key
        ref = index[n, w, a, EMPIRICAL, g]
        require(all(r[k] == ref[k] for k in ("split", "density", "rep", "true_edges")),
                "unpaired balanced search")
        require(r["status"] in ("ok", "QueryLimit", "method_error")
                and (r["status"] != "ok" or (all(0 <= r[k] <= 1 for k in prior.METRICS)
                     and 0 <= r["retained"] <= r["true_edges"] and r["fp"] >= 0)), "invalid balanced score")
        index[key] = r
    require(not expected, "missing balanced search")
    return index


def add_bands(pairs, draws):
    """Simultaneous intervals for eight balanced KCI vs GCM cells and all 24 comparisons."""
    for label, group, size in (
        ("simultaneous_8", [(r, d) for r, d in pairs if (r["left"], r["right"]) == PAIRS[0]], 8),
        ("simultaneous_24", pairs, 24),
    ):
        require(len(group) == size, "wrong number of simultaneous comparisons")
        matrix = np.array([d for _, d in group])
        intervals = prior.fixed_alpha.bands(matrix, draws)
        for (row, _), (point, lo, hi) in zip(group, zip(*intervals), strict=True):
            require(abs(point - row["difference"]) < 1e-12, "wrong paired difference")
            row[label + "_lo"], row[label + "_hi"] = lo, hi


def analyze(archived, new):
    index, graphs = index_trials(archived, new), prior.graph_ids()
    draws = prior.base.resamples(prior.ng.PLAN["evaluation_per_density"], 2)
    fixed, contrasts, adjacency = [], [], []
    for n, w, a in product(prior.SIZES, prior.PLAN["omega"], prior.PLAN["alpha"]):
        values = {}
        for method in METHODS:
            trials = [index[n, w, a, method, g] for g in graphs]
            completed = [r for r in trials if r["status"] == "ok"]
            counts = {f"lost_at_{i}": sum(r[f"lost_at_{i}"] for r in completed)
                      for i in range(prior.ng.PLAN["depth"] + 1)}
            for metric in prior.METRICS:
                values[method, metric] = np.array([r[metric] if r["status"] == "ok" else 0. for r in trials])
            means = {k: values[method, k].mean() for k in prior.METRICS}
            fixed.append(dict(n=n, omega=w, alpha=a, method=method, **means, **prior.resources(trials),
                              true_edges=sum(r["true_edges"] for r in completed), **counts))
        for left, right in PAIRS:
            for metric in prior.METRICS:
                delta = values[left, metric] - values[right, metric]
                row = dict(n=n, omega=w, alpha=a, left=left, right=right, metric=metric,
                           **prior.interval(delta, draws, "difference"),
                           simultaneous_8_lo=None, simultaneous_8_hi=None,
                           simultaneous_24_lo=None, simultaneous_24_hi=None,
                           wins=int(sum(delta > 0)), ties=int(sum(delta == 0)), losses=int(sum(delta < 0)))
                contrasts.append(row)
                if metric == "adj_f1":
                    adjacency.append((row, delta))
    add_bands(adjacency, draws)
    return dict(fixed=fixed, contrasts=contrasts)


def classify(search, skeleton, separate):
    """Keep conditional null queries and classify surviving nonedges at every order."""
    if search["status"] != "ok":
        return None, None
    extra = set(map(tuple, search["edges"])) - skeleton
    conditional, marginal_hits, conditional_hits = {}, set(), set()
    for i, j, z, p in search["trace"]:
        if separate(i, j, tuple(z)):
            rejected = p <= search["alpha"]
            if z:
                conditional[i, j, tuple(z)] = rejected
            if (i, j) in extra:
                require(rejected, "surviving nonedge with accepted separation")
                (conditional_hits if z else marginal_hits).add((i, j))
    counts = dict(fp=len(extra), tested=len(marginal_hits | conditional_hits),
                  untested=len(extra - marginal_hits - conditional_hits),
                  marginal_only=len(marginal_hits - conditional_hits),
                  positive_only=len(conditional_hits - marginal_hits), both=len(marginal_hits & conditional_hits))
    return conditional, counts


def diagnostics(paths, fixed):
    """Pool null decisions by order and count false adjacencies separately."""
    details, nulls, false = [], [], []
    depth = prior.ng.PLAN["depth"]
    fields = ("fp", "tested", "untested", "marginal_only", "positive_only", "both")
    for row in fixed:
        n, w, a, method = (row[k] for k in ("n", "omega", "alpha", "method"))
        meta = dict(n=n, omega=w, alpha=a, method=method)
        group = []
        for g in prior.graph_ids():
            panel = paths[n, w, a, g]
            require(panel.keys() == set(METHODS), "missing method on comparison graph")
            own, hits = panel[method]
            if own is None:
                continue
            common = all(panel[m][0] is not None for m in METHODS)
            shared = set(own).intersection(*(panel[m][0] for m in METHODS)) if common else set()
            out = dict(meta, graph_id=g, **hits, all_completed=int(common))
            for name, subset in (("own", own), ("common", shared)):
                for order in range(1, depth+1):
                    queries = [q for q in subset if len(q[2]) == order]
                    out[f"{name}_tested_{order}"] = len(queries)
                    out[f"{name}_rejected_{order}"] = sum(own[q] for q in queries)
            group.append(out)
        counts = {k: sum(r[k] for r in group) for k in fields}
        require(counts["fp"] == row["fp"] and len(group) == row["completed"], "wrong false edges")
        false.append(dict(meta, completed=len(group), **counts))
        details.extend(group)
        for name in ("own", "common"):
            completed = len(group) if name == "own" else sum(r["all_completed"] for r in group)
            for order in ("all", *range(1, depth+1)):
                orders = range(1, depth+1) if order == "all" else [order]
                tested, rejected = [sum(r[f"{name}_{k}_{z}"] for z in orders for r in group)
                                    for k in ("tested", "rejected")]
                nulls.append(dict(meta, scope=name, order=order, completed=completed, tested=tested,
                                  rejected=rejected, rate=rejected/tested if tested else None))
    return dict(paths=details, nulls=nulls, false=false)
