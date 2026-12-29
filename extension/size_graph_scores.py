"""Paired differences across tests and nested sample sizes, stratified by graph density."""
from itertools import product

import numpy as np

from extension import fixed_alpha
from extension.frequency_scores import METHODS, METRICS, base, resources
from extension.size_graph import PLAN, ng
from extension.summarize_networks import require


SIZES = PLAN["prefix"], PLAN["n"]


def graph_ids():
    return [g for g, t in enumerate(ng.layers.schedule(ng.PLAN)) if t["split"] == PLAN["split"]]


def index_trials(rows):
    tasks = list(ng.layers.schedule(ng.PLAN))
    expected = set(product(SIZES, PLAN["omega"], PLAN["alpha"], METHODS, graph_ids()))
    index = {}
    for r in rows:
        key = tuple(r[k] for k in ("n", "omega", "alpha", "method", "graph_id"))
        require(key in expected and all(tasks[key[-1]][k] == r[k] for k in ("split", "density", "rep")),
                "unpaired or duplicate trial")
        expected.remove(key)
        require(r["status"] in ("ok", "method_error", "QueryLimit")
                and (r["status"] != "ok" or all(0 <= r[k] <= 1 for k in METRICS)),
                "invalid search record")
        index[key] = r
    require(not expected, "missing trial")
    return index


def interval(delta, draws, name):
    lo, hi = base.comparison(delta[draws].mean(axis=1))
    return {name: delta.mean(), name+"_lo": lo, name+"_hi": hi}


def paired(old, new, draws):
    """Each vector holds one KCI minus GCM difference per evaluation graph."""
    return dict(**interval(old, draws, "difference_256"), **interval(new, draws, "difference_1024"),
                **interval(new-old, draws, "change"), **interval(new-.5*old, draws, "minus_half"),
                wins=int(sum(new > 0)), ties=int(sum(new == 0)), losses=int(sum(new < 0)))


def analyze(rows):
    index, graphs = index_trials(rows), graph_ids()
    draws = base.resamples(ng.PLAN["evaluation_per_density"], 2)
    fixed, contrasts, adjacency = [], [], []
    for w, a in product(PLAN["omega"], PLAN["alpha"]):
        values = {}
        for n, method in product(SIZES, METHODS):
            trials = [index[n, w, a, method, g] for g in graphs]
            group = [r for r in trials if r["status"] == "ok"]
            counts = {f"lost_at_{i}": sum(r[f"lost_at_{i}"] for r in group) for i in range(ng.PLAN["depth"]+1)}
            for metric in METRICS:
                values[n, method, metric] = np.array([r[metric] if r["status"] == "ok" else 0. for r in trials])
            means = {k: values[n, method, k].mean() for k in METRICS}
            fixed.append(dict(n=n, omega=w, alpha=a, method=method, **means, **resources(trials),
                              true_edges=sum(r["true_edges"] for r in group), **counts))
        for metric in METRICS:
            old, new = (values[n, METHODS[0], metric] - values[n, METHODS[1], metric] for n in SIZES)
            contrasts.append(dict(omega=w, alpha=a, metric=metric, **paired(old, new, draws),
                                  simultaneous_lo=None, simultaneous_hi=None))
            if metric == "adj_f1":
                adjacency.append(new)
    bands = fixed_alpha.bands(np.array(adjacency), draws)
    adj_rows = (r for r in contrasts if r["metric"] == "adj_f1")
    for row, (delta, lo, hi) in zip(adj_rows, zip(*bands), strict=True):
        require(abs(row["difference_1024"] - delta) <= 1e-12, "different paired estimate")
        row.update(simultaneous_lo=lo, simultaneous_hi=hi)
    return dict(fixed=fixed, contrasts=contrasts)
