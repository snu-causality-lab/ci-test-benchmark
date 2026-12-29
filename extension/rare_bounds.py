"""Paired rare-minus-balanced contrasts with missing native decisions."""

import json
from collections import Counter
from itertools import product
from math import fsum, isfinite
from statistics import median

from scipy.stats import beta


REPLICATES = {"null": 500, "alternative": 300}
SIZES = (160, 256)
DESIGNS = ("balanced", "rare")
METHOD_COUNT = 6
# Two rejection endpoints and one failure difference, each with two discordance
# probabilities. Bonferroni covers all methods, splits and sample sizes together.
PROBABILITIES = METHOD_COUNT * len(REPLICATES) * len(SIZES) * 3 * 2


def _interval(k, total):
    """Two-sided Clopper–Pearson interval for one discordance probability."""
    tail = .05 / (2 * PROBABILITIES)
    lo = float(beta.ppf(tail, k, total-k+1)) if k else 0.
    hi = float(beta.isf(tail, k+1, total-k)) if k < total else 1.
    return lo, hi


def _difference(rare, balanced, name):
    plus = minus = 0
    for x, y in zip(rare, balanced, strict=True):
        plus += x > y
        minus += x < y
    total = len(rare)
    pos_lo, pos_hi = _interval(plus, total)
    neg_lo, neg_hi = _interval(minus, total)
    return {name+"_rare_only": plus, name+"_balanced_only": minus, name: (plus-minus)/total,
            name+"_lo": pos_lo-neg_hi, name+"_hi": pos_hi-neg_lo}


def _nonnegative(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x) and x >= 0


def _rate(meta, design, records):
    total = REPLICATES[meta["split"]]
    if len(records) != total:
        raise ValueError(f"expected {total} paired attempts for {meta}, {design}")
    reasons = Counter()
    least, most, failed = [], [], []
    for i, row in enumerate(records):
        status, p = row.get("status"), row.get("p")
        if (not isinstance(status, str) or not status.strip() or "p" not in row
                or (status == "ok" and (not _nonnegative(p) or p > 1))
                or (status != "ok" and p is not None)):
            raise ValueError(f"invalid test response for {meta}, {design}, replicate {i}")
        if (not all(_nonnegative(row.get(k)) for k in ("cpu_s", "wall_s", "peak_mib"))
                or type(row.get("warnings")) is not int or row["warnings"] < 0):
            raise ValueError(f"invalid resources for {meta}, {design}, replicate {i}")
        if p is None:
            reasons[status] += 1
        least.append(int(p is not None and p <= .05))
        most.append(int(p is None or p <= .05))
        failed.append(int(p is None))

    rejected, failures = sum(least), sum(failed)
    completed = total - failures
    cpu = [r["cpu_s"] for r in records]
    wall = [r["wall_s"] for r in records]
    rate = dict(meta, design=design, scheduled=total, completed=completed, rejected=rejected,
                complete_case_rate=rejected/completed if completed else None,
                lower=rejected/total, upper=(rejected+failures)/total,
                failures=failures, failure_rate=failures/total,
                failure_counts=json.dumps(reasons, sort_keys=True, separators=(",", ":")),
                median_cpu_s=float(median(cpu)), median_wall_s=float(median(wall)),
                total_cpu_s=fsum(cpu), total_wall_s=fsum(wall),
                max_peak_mib=float(max(r["peak_mib"] for r in records)),
                warnings=sum(r["warnings"] for r in records),
                warned_calls=sum(r["warnings"] > 0 for r in records))
    return rate, (least, most, failed)


def analyze(calls):
    """Summarize ordered attempts, pairing designs by replicate position within each cell.

    Each missing decision may be either zero or one. The two endpoint intervals
    cover both population bounds simultaneously. [lower_lo, upper_hi] covers
    the entire range of compatible rejection differences.
    """
    methods = {method for method, split, n, design in calls}
    if (len(methods) != METHOD_COUNT or not all(isinstance(m, str) and m.strip() for m in methods)
            or set(calls) != set(product(methods, REPLICATES, SIZES, DESIGNS))):
        raise ValueError("expected both designs at each sample size and split for six methods")
    rates, contrasts = [], []
    for method, split, n in product(sorted(methods), REPLICATES, SIZES):
        meta = dict(method=method, split=split, n=n)
        decisions = {}
        for design in DESIGNS:
            rate, decisions[design] = _rate(meta, design, calls[method, split, n, design])
            rates.append(rate)
        b_min, b_max, b_fail = decisions["balanced"]
        r_min, r_max, r_fail = decisions["rare"]
        # The sharp lower difference assigns rare failures to nonrejection
        # and balanced failures to rejection. Reverse these for the upper bound.
        contrasts.append(dict(meta, pairs=REPLICATES[split],
                              **_difference(r_min, b_max, "lower"),
                              **_difference(r_max, b_min, "upper"),
                              **_difference(r_fail, b_fail, "failure")))
    return rates, contrasts
