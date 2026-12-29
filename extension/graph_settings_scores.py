"""Compare fixed-query rejection and PC-Stable scores on the same paired DAG draws."""
from itertools import product
from math import isfinite

import numpy as np

from extension import graph_nulls_summary as prior, graph_settings as study
from extension.frequency_scores import resources
from extension.graph_settings import ng
from extension.summarize_networks import require


PLAN = study.prior.PLAN
NULL_METHODS = (*prior.METHODS, *study.CONFIGS)
SEARCH_METHODS = tuple(m for m in NULL_METHODS if m != PLAN["additional_reference"])
TOTALS = {"all": sum(PLAN["counts"]), "common": 686}


def design():
    tasks = list(ng.layers.schedule(ng.PLAN))
    strata = {i: t["density"] for i, t in enumerate(tasks) if t["split"] == PLAN["split"]}
    n = ng.PLAN["evaluation_per_density"]
    require(list(strata.values()) == [d for d in ng.PLAN["density"] for _ in range(n)],
            "unexpected density order")
    draws = prior.bootstrap.resamples(n, 2)
    require(draws.shape == (PLAN["bootstrap"], len(strata)), "wrong graph resampling schedule")
    return strata, draws


def ratio(k, n, draws):
    """Use the original graph-level ratio of totals and omit numerically constant draws."""
    point, values = prior.ratio(k, n, draws)
    if values is not None and np.ptp(values) <= 64*np.finfo(float).eps:
        values = None
    return point, values


def interval(values):
    return prior.bootstrap.comparison(values) if values is not None else (None, None)


def null_index(rows, strata):
    """Keep graphs with no eligible queries. Match denominator counts before resampling."""
    index, sizes = {}, {}
    for r in rows:
        g, w, subset, m = int(r["graph_id"]), float(r["omega"]), r["subset"], r["method"]
        key = w, subset, m, g
        require(g in strata and strata[g] == r["density"] and w in PLAN["omega"] and subset in TOTALS
                and m in NULL_METHODS and key not in index, "unpaired or duplicate fixed graph")
        n, done, k = (int(r[field]) for field in ("scheduled", "completed", "rejected"))
        require(0 <= k <= done <= n and sizes.setdefault((g, subset), n) == n, "invalid query counts")
        index[key] = n, done, k
    require(len(index) == len(strata)*len(TOTALS)*len(NULL_METHODS)*len(PLAN["omega"]), "missing fixed graph")
    for subset, total in TOTALS.items():
        require(sum(sizes[g, subset] for g in strata) == total, "different query bank")
    for w, m, g in product(PLAN["omega"], NULL_METHODS, strata):
        n, done, k = index[w, "all", m, g]
        nc, dc, kc = index[w, "common", m, g]
        require(0 <= k-kc <= done-dc <= n-nc, "common queries inconsistent with the full bank")
    return index


def null_tables(rows, strata, draws):
    index = null_index(rows, strata)
    rates, comparisons, resampled = [], [], []
    for w, subset in product(PLAN["omega"], TOTALS):
        group = {m: np.array([index[w, subset, m, g] for g in strata]).T for m in NULL_METHODS}
        scheduled = group[NULL_METHODS[0]][0]
        support = {d+"_graphs": sum(int(n > 0) for n, s in zip(scheduled, strata.values()) if s == d)
                   for d in ng.PLAN["density"]}
        total = int(scheduled.sum())
        meta = dict(n=PLAN["n"], omega=w, alpha=PLAN["alpha"], subset=subset, scheduled=total, **support)
        for m, (_, completed, rejected) in group.items():
            done, hits = int(completed.sum()), int(rejected.sum())
            point, values = ratio(rejected, completed, draws)
            lo, hi = interval(values)
            rates.append(dict(meta, method=m, completed=done, failures=total-done, rejected=hits,
                              rate=point, lo=lo, hi=hi, worst_low=hits/total, worst_high=(hits+total-done)/total))
        for left, right in study.PAIRS:
            (_, a, x), (_, b, y) = group[left], group[right]
            complete = np.array_equal(a, scheduled) and np.array_equal(b, scheduled)
            point, values = ratio(x-y, scheduled, draws) if complete else (None, None)
            lo, hi = interval(values)
            comparisons.append(dict(meta, left=left, right=right, left_completed=int(a.sum()),
                                    right_completed=int(b.sum()), difference=point, lo=lo, hi=hi))
            resampled.append(values)
    require(len(comparisons) == 30, "changed fixed-query comparison grid")
    prior.bands(comparisons, resampled)
    return rates, comparisons


def search_index(rows, strata):
    """Normalize typed trial records and the same fields loaded from release CSVs."""
    index, samples, truth = {}, {}, {}
    for r in rows:
        g, w, a, m = int(r["graph_id"]), float(r["omega"]), float(r["alpha"]), r["method"]
        key = w, a, m, g
        require(g in strata and r["density"] == strata[g] and r["split"] == PLAN["split"]
                and int(r.get("n", PLAN["n"])) == PLAN["n"] and w in PLAN["omega"]
                and a in study.thresholds(dict(omega=w)) and m in SEARCH_METHODS and key not in index,
                "unpaired or duplicate graph search")
        if r.get("data_sha256"):
            require(samples.setdefault((g, w), r["data_sha256"]) == r["data_sha256"], "different observations")
        status = r["status"]
        require(status in ("ok", "method_error", "QueryLimit"), "unknown search status")
        x = {field: float(r[field]) for field in ("wall_s", "cpu_s", "rss_mib")}
        x.update({field: int(r[field]) for field in ("queries", "warning_count", "true_edges")})
        require(all(isfinite(v) and v >= 0 for v in x.values()) and
                truth.setdefault(g, x["true_edges"]) == x["true_edges"], "invalid resources or target")
        if status == "ok":
            x.update(retained=int(r["retained"]), fp=int(r["fp"]), adj_f1=float(r["adj_f1"]),
                     collider_f1=float(r["collider_f1"]))
            require(0 <= x["retained"] <= x["true_edges"] and x["fp"] >= 0
                    and 0 <= x["adj_f1"] <= 1 and 0 <= x["collider_f1"] <= 1, "invalid search score")
        else:
            x.update(adj_f1=0., collider_f1=0.)
        index[key] = dict(x, status=status)
    return index


def search_tables(rows, strata, draws):
    index = search_index(rows, strata)
    fixed, comparisons, resampled = [], [], []
    for w in PLAN["omega"]:
        for a in study.thresholds(dict(omega=w)):
            meta = dict(n=PLAN["n"], omega=w, alpha=a)
            values, completed = {}, {}
            for m in SEARCH_METHODS:
                require(all((w, a, m, g) in index for g in strata), "missing graph search")
                group = [index.pop((w, a, m, g)) for g in strata]
                cost = resources(group)
                values[m] = np.array([r["adj_f1"] for r in group])
                completed[m] = cost["completed"]
                fixed.append(dict(meta, method=m, adj_f1=values[m].mean(),
                                  collider_f1=np.mean([r["collider_f1"] for r in group]),
                                  **cost, failures=len(group)-completed[m],
                                  true_edges=sum(r["true_edges"] for r in group if r["status"] == "ok"),
                                  warnings=sum(r["warning_count"] for r in group),
                                  total_wall_s=sum(r["wall_s"] for r in group)))
            for left, right in study.PAIRS:
                complete = completed[left] == completed[right] == len(strata)
                diff = values[left] - values[right]
                point, samples = ratio(diff, np.ones(len(diff), int), draws) if complete else (None, None)
                lo, hi = interval(samples)
                comparisons.append(dict(meta, left=left, right=right, scheduled=len(strata),
                                        left_completed=completed[left], right_completed=completed[right],
                                        difference=point, lo=lo, hi=hi,
                                        wins=int(sum(diff > 0)) if complete else None,
                                        ties=int(sum(diff == 0)) if complete else None,
                                        losses=int(sum(diff < 0)) if complete else None))
                resampled.append(samples)
    require(not index and len(comparisons) == 20, "changed search comparison grid")
    prior.bands(comparisons, resampled)
    return fixed, comparisons


def analyze(trials, fixed):
    """Use a common stratified bootstrap, with distinct corrections for the two outcomes."""
    strata, draws = design()
    search, search_contrasts = search_tables(trials, strata, draws)
    nulls, null_contrasts = null_tables(fixed, strata, draws)
    return dict(search=search, search_contrasts=search_contrasts, nulls=nulls, null_contrasts=null_contrasts)
