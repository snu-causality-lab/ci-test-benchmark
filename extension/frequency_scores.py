"""Paired PC-Stable scores on shared DAGs for two training grids."""

from statistics import median

import numpy as np

from extension import nonlinear_graphs_summary as base
from extension.summarize_networks import require


OMEGAS = (.4, .8, 1.6)
METHODS = ("kci_causal_learn", "gcm_krr")
ALPHAS = (.05, .01, .10, .20, .30, .50)
METRICS = ("adj_f1", "collider_f1")
GRIDS = (("original", 3), ("expanded", 6))


def index_trials(rows, tasks):
    index = {}
    for r in rows:
        gid = r["graph_id"]
        key = r["omega"], r["method"], r["alpha"], gid
        require(key not in index and key[0] in OMEGAS and key[1] in METHODS and key[2] in ALPHAS
                and 0 <= gid < len(tasks) and all(r[k] == tasks[gid][k] for k in ("split", "density")),
                "duplicate, unpaired or unexpected graph search")
        require(r["status"] in ("ok", "method_error", "QueryLimit"), "unknown search status")
        if r["status"] == "ok":
            require(all(0 <= r[m] <= 1 for m in METRICS) and r["retained"] >= 0 and r["fp"] >= 0,
                    "invalid successful search")
        index[key] = r
    require(len(index) == len(tasks)*len(OMEGAS)*len(METHODS)*len(ALPHAS), "missing graph search")
    return index


def means(groups, draws):
    """Index zero is the point estimate. Remaining indices share paired DAG draws."""
    x = np.array([[[r[k] if r["status"] == "ok" else 0. for k in METRICS] for r in group]
                  for group in groups], dtype=float)
    return np.concatenate((x.mean(axis=1, keepdims=True), x[:, draws].mean(axis=2)), axis=1)


def resources(group):
    good = [r for r in group if r["status"] == "ok"]
    return dict(scheduled=len(group), completed=len(good), tp=sum(r["retained"] for r in good),
                fp=sum(r["fp"] for r in good), median_queries=median(r["queries"] for r in group),
                median_wall_s=median(r["wall_s"] for r in group), median_cpu_s=median(r["cpu_s"] for r in group),
                total_cpu_s=sum(r["cpu_s"] for r in group), max_worker_mib=max(r["rss_mib"] for r in group))


def score(index, omega, method, splits, tables):
    groups = {split: [[index[omega, method, a, g] for g in ids] for a in ALPHAS]
              for split, (ids, _) in splits.items()}
    train, test = (means(groups[split], draws) for split, (_, draws) in splits.items())
    details, results = [], {}
    for i, a in enumerate(ALPHAS):
        row = dict(omega=omega, method=method, alpha=a, training_adj_f1=train[i, 0, 0],
                   adj_f1=test[i, 0, 0], collider_f1=test[i, 0, 1], **resources(groups["evaluation"][i]))
        tables["fixed"].append(row)
        details.append(row)
        results["fixed", a] = a, test[i], test[i]
    for rule, width in GRIDS:
        # np.argmax retains the first maximum in manifest order.
        picks = train[:width, :, 0].argmax(axis=0)
        selected = picks[0]
        tables["selection"].append(dict(rule=rule, **details[selected]))
        for j, a in enumerate(ALPHAS[:width]):
            count = int(np.sum(picks[1:] == j))
            tables["frequencies"].append(dict(omega=omega, method=method, rule=rule, alpha=a,
                                               count=count, frequency=count / (len(picks)-1)))
        results[rule, None] = ALPHAS[selected], test[selected], test[picks, np.arange(len(picks))]
    return results


def intervals(conditional, repeated):
    lo, hi = base.comparison(conditional[1:])
    low, high = base.comparison(repeated[1:])
    return dict(difference=conditional[0], conditional_lo=lo, conditional_hi=hi,
                reselected_lo=low, reselected_hi=high)


def analyze(rows):
    """Reuse the original train/test draws across methods, grids and frequencies."""
    tasks = list(base.layers.schedule(base.PLAN))
    index = index_trials(rows, tasks)
    splits = {}
    for stream, split in enumerate(("training", "evaluation"), 1):
        ids = [g for g, task in enumerate(tasks) if task["split"] == split]
        splits[split] = ids, base.resamples(base.PLAN[split + "_per_density"], stream)
    tables = dict(fixed=[], selection=[], frequencies=[], contrasts=[], changes=[])
    for omega in OMEGAS:
        kci, gcm = (score(index, omega, m, splits, tables) for m in METHODS)
        differences = {}
        for key, (ak, fixed_k, repeated_k) in kci.items():
            ag, fixed_g, repeated_g = gcm[key]
            fixed, repeated = fixed_k - fixed_g, repeated_k - repeated_g
            for j, metric in enumerate(METRICS):
                tables["contrasts"].append(dict(omega=omega, rule=key[0], alpha_kci=ak, alpha_gcm=ag,
                                                metric=metric, kci=fixed_k[0, j], gcm=fixed_g[0, j],
                                                **intervals(fixed[:, j], repeated[:, j])))
            if key[0] != "fixed":
                differences[key[0]] = np.stack((fixed, repeated))
        change = differences["expanded"] - differences["original"]
        for j, metric in enumerate(METRICS):
            tables["changes"].append(dict(omega=omega, metric=metric, original=differences["original"][0, 0, j],
                                          expanded=differences["expanded"][0, 0, j], **intervals(*change[:, :, j])))
    return tables
