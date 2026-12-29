"""Paired rejection rates for fixed tests of a shared nonlinear parent."""

from itertools import product
from math import isfinite

import numpy as np
from scipy.stats import binomtest

from ci_benchmark.metrics import reference_ranks, wilson
from extension.budget_scale import check
from extension.shared_parent import PLAN, SETTINGS


PAIRS = [("kci", "balanced_wide_1_gamma", "empirical"), ("gcm_krr", "cv", "0.001"),
         ("rcit", "25", "100"), ("rcot", "25", "100"), ("crt_local_kde", "0.3", "0.5")]
EVALUATION = ("null", "positive", "negative")


def collect(rows, designs):
    """Place every attempt at its scheduled position, preserving failed attempts."""
    streams = {(w, d, m, k, s): [None]*n for w, d in designs for m, k in SETTINGS
               for s, n in PLAN["counts"].items()}
    for r in rows:
        key = (r["omega"], r["dz"], r["method"], r["setting"], r["split"])
        i, p, status = r["rep"], r["p"], r["status"]
        check(key in streams and isinstance(i, int) and 0 <= i < len(streams[key])
              and streams[key][i] is None, "unplanned or duplicate shared-parent trial")
        check(isinstance(status, str) and status and
              ((status == "ok" and p is not None and 0 <= p <= 1) or
               (status != "ok" and p is None)), "invalid test response")
        costs = (r["wall_s"], r["cpu_s"], r["warnings"], r["rss_mib"])
        check(isinstance(r["warnings"], int) and all(isfinite(x) and x >= 0 for x in costs),
              "invalid trial resources")
        streams[key][i] = (p, *costs)
    values, costs = {}, []
    for key, records in streams.items():
        check(None not in records, "missing shared-parent trial")
        w, d, m, k, split = key
        p, wall, cpu, warnings, rss = np.asarray(records, dtype=float).T
        values[key] = p
        costs.append(dict(omega=w, dz=d, method=m, setting=k, split=split, scheduled=len(p),
                          completed=int(np.isfinite(p).sum()), failures=int(np.isnan(p).sum()),
                          warnings=int(warnings.sum()), warned_calls=int(np.count_nonzero(warnings)),
                          median_wall_s=np.median(wall), median_cpu_s=np.median(cpu),
                          total_wall_s=wall.sum(), total_cpu_s=cpu.sum(), max_worker_mib=rss.max()))
    return values, costs


def calibration(ref, indices):
    """A tie at the kth reference value never rejects under the inclusive rank rule."""
    k = int((len(ref) + 1) * PLAN["alpha"])
    check(k > 0, "too few calibration trials")
    if np.isnan(ref).any():
        # Every attainable cutoff lies between the extrema obtained by completing the bank.
        low, high = (np.partition(np.nan_to_num(ref, nan=x), k-1)[k-1] for x in (0., 1.))
        return None, None, low, high
    cut = np.partition(ref, k-1)[k-1]
    resampled = ref[indices]
    resampled.partition(k-1, axis=1)
    return cut, resampled[:, k-1].copy(), cut, cut


def interval(values, *, discrete=False):
    return np.quantile(values, [.025, .975], method="inverted_cdf" if discrete else "linear")


def simultaneous(k, total, count):
    """Clopper–Pearson interval with a Bonferroni correction for count probabilities."""
    return binomtest(k, total).proportion_ci(confidence_level=1-.05/count, method="exact")


def rate(meta, p, ix, ref, calibration_result, cells):
    """Return observed decisions and bootstrap counts only for complete streams."""
    matched = meta["rule"] == "matched"
    total = len(p)
    good = np.isfinite(p)
    cutoff, cuts, low, high = calibration_result if matched else (PLAN["alpha"], None, None, None)
    lo_cut, hi_cut = interval(cuts, discrete=True) if cuts is not None else (None, None)
    if matched:
        # A failed evaluation contributes zero to the lower bound. Even p=0 cannot
        # reject if the maximum possible cutoff is zero.
        least = np.count_nonzero(p < low)
        most = np.count_nonzero(np.nan_to_num(p, nan=0.) < high)
    else:
        least = np.count_nonzero(p <= cutoff)
        most = least + np.count_nonzero(~good)
    row = dict(meta, scheduled=total, completed=int(good.sum()),
               reference_n=len(ref) if matched else 0,
               reference_completed=int(np.isfinite(ref).sum()) if matched else 0,
               cutoff=cutoff, cutoff_lo=lo_cut, cutoff_hi=hi_cut,
               reference_at_cutoff=np.count_nonzero(ref == cutoff) if matched and cutoff is not None else None,
               evaluation_at_cutoff=np.count_nonzero(p == cutoff) if cutoff is not None and good.all() else None,
               worst_low=least/total, worst_high=most/total,
               rejections=None, rate=None, lo=None, hi=None, simultaneous_lo=None, simultaneous_hi=None)
    if cutoff is None or not good.all():
        return row, None
    if matched:
        decisions = reference_ranks(ref, p) <= PLAN["alpha"]
        check(np.array_equal(decisions, p < cutoff), "strict cutoff disagrees with inclusive ranks")
        counts = np.count_nonzero(p[ix] < cuts[:, None], axis=1)
        lo, hi = interval(counts/total)
    else:
        decisions = p <= cutoff
        counts = np.count_nonzero(decisions[ix], axis=1)
        lo, hi = wilson(least, total)
        if meta["split"] == "null":
            row["simultaneous_lo"], row["simultaneous_hi"] = simultaneous(least, total, cells)
    check(least == most == np.count_nonzero(decisions), "incorrect rejection bounds")
    row.update(rejections=least, rate=least/total, lo=lo, hi=hi)
    return row, (decisions, counts)


def contrast(meta, left, right, cells):
    a, x = left
    b, y = right
    n = a["scheduled"]
    row = dict(meta, scheduled=n, worst_low=a["worst_low"] - b["worst_high"],
               worst_high=a["worst_high"] - b["worst_low"],
               left_only=None, right_only=None, diff=None, lo=None, hi=None,
               simultaneous_lo=None, simultaneous_hi=None)
    if x is None or y is None:
        return row
    only_a = np.count_nonzero(x[0] & ~y[0])
    only_b = np.count_nonzero(y[0] & ~x[0])
    lo, hi = interval((x[1] - y[1])/n)
    diff = (only_a-only_b)/n
    row.update(left_only=only_a, right_only=only_b, diff=diff, worst_low=diff, worst_high=diff, lo=lo, hi=hi)
    if meta["rule"] == "native" and meta["split"] == "null":
        # Project simultaneous intervals for both discordance probabilities. This
        # remains conservative even when the observed decisions always agree.
        l1, h1 = simultaneous(only_a, n, 2*cells)
        l2, h2 = simultaneous(only_b, n, 2*cells)
        row.update(simultaneous_lo=l1-h2, simultaneous_hi=h1-l2)
    return row


def analyze(rows):
    designs = list(product(PLAN["omega"], PLAN["dz"]))
    values, costs = collect(rows, designs)
    rng = np.random.default_rng(PLAN["bootstrap_seed"])
    # A draw resamples each independent split once. Reuse its indices across every
    # method, setting, frequency and dimension, and its reference bank across splits.
    indices = {s: rng.integers(n, size=(PLAN["bootstrap"], n)) for s, n in PLAN["counts"].items()}
    rates, paired = [], []
    for w, d in designs:
        panel = {}
        for method, setting in SETTINGS:
            ref = values[w, d, method, setting, "reference"]
            cuts = calibration(ref, indices["reference"])
            for split, rule in product(EVALUATION, ("native", "matched")):
                meta = dict(omega=w, dz=d, method=method, setting=setting, split=split,
                            rho=PLAN["correlations"][split], rule=rule)
                p = values[w, d, method, setting, split]
                result = rate(meta, p, indices[split], ref, cuts, len(designs)*len(SETTINGS))
                panel[method, setting, split, rule] = result
                rates.append(result[0])
        for (method, a, b), split, rule in product(PAIRS, EVALUATION, ("native", "matched")):
            meta = dict(omega=w, dz=d, method=method, left=a, right=b, split=split,
                        rho=PLAN["correlations"][split], rule=rule)
            paired.append(contrast(meta, panel[method, a, split, rule], panel[method, b, split, rule],
                                   len(designs)*len(PAIRS)))
    return dict(rates=rates, paired=paired, costs=costs)
