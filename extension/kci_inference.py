"""Select KCI settings on independent simulations and compare paired evaluation draws."""

import numpy as np

from ci_benchmark.metrics import reference_ranks, wilson
from ci_benchmark.runner import seed_for
from extension.challenge import PLAN as CHALLENGE, SPLITS, check
from extension.challenge_summary import bootstrap, interval, rates, samples

DEVELOPMENT = ("dev_null", "dev_local_3", "dev_localized")
MODES = ("native", "rank")


def select(plan, case, streams):
    """Use development draws only. Every eligible method has the same denominator."""
    low, high = plan["band"]
    rows = []
    for method in plan["methods"]:
        row = dict(case=case, method=method)
        for split in DEVELOPMENT:
            p = streams[method, split]
            row[split + "_scheduled"] = len(p)
            row[split + "_completed"] = np.count_nonzero(np.isfinite(p))
            row[split + "_rejected"] = np.count_nonzero(p <= plan["alpha"])
        complete = all(row[s + "_completed"] == row[s + "_scheduled"] for s in DEVELOPMENT)
        nulls = row["dev_null_completed"]
        size = row["dev_null_rejected"] / nulls if nulls else None
        attempts = sum(row[s + "_completed"] for s in DEVELOPMENT[1:])
        rejected = sum(row[s + "_rejected"] for s in DEVELOPMENT[1:])
        rows.append(dict(row, dev_size=size, dev_power=rejected / attempts if attempts else None,
                         complete=complete, eligible=complete and low <= size <= high))
    eligible = [r for r in rows if r["eligible"]]
    # Python max keeps the first maximum, i.e. the first setting in manifest order.
    choice = max(eligible, key=lambda r: r["dev_power"]) if eligible else rows[0]
    for row in rows:
        row.update(chosen=row is choice, fallback=not eligible)
    return rows


def evaluate(p, ref, ix, rx, alpha):
    """Keep observed rates and failure bounds even where paired inference is unavailable."""
    valid = np.count_nonzero(np.isfinite(p))
    nr = np.count_nonzero(np.isfinite(ref))
    stats = rates(p, ref, alpha)
    rejected = np.count_nonzero(p <= alpha)
    lo, hi = wilson(rejected, valid)
    ranked = reference_ranks(ref, p[np.isfinite(p)]) if nr == len(ref) else None
    stats.update(scheduled=len(p), completed=valid, valid_reference=nr, native_rejected=rejected,
                 native_rate_lo=lo, native_rate_hi=hi,
                 rank_rejected=np.count_nonzero(ranked <= alpha) if ranked is not None else None)
    native = rank = None
    if valid == len(p):
        if nr == len(ref):
            native, rank = bootstrap(p, ref, ix, rx, alpha)
        else:
            native = (p[ix] <= alpha).mean(axis=1)
    limits = interval(rank, "rank_rate")
    stats.update(rank_rate_lo=limits["rank_rate_lo"], rank_rate_hi=limits["rank_rate_hi"])
    return stats, {"native": native, "rank": rank}


def analyze(plan, case, streams):
    """Conditional on the development choice, share indices across methods and nested dimensions."""
    methods, counts = plan["methods"], plan["counts"]
    check(0 <= case < 8, "unexpected challenge case")
    check(methods and len(set(methods)) == len(methods), "invalid method list")
    check(set(counts) == set(DEVELOPMENT + SPLITS), "unexpected streams")
    check(set(streams) == {(m, s) for m in methods for s in counts}, "incomplete method schedule")
    for (method, split), p in streams.items():
        check(p.shape == (counts[split],) and len(p) > 0, f"unpaired rows for {method}/{split}")
        check(np.all(np.isnan(p) | ((0 <= p) & (p <= 1))), f"invalid p-value for {method}/{split}")
    pairs = [(m, methods[0]) for m in methods[1:]] + [tuple(pair) for pair in plan["pairs"]]
    pairs = list(dict.fromkeys(pairs))
    check(all(m in methods and c in methods and m != c for m, c in pairs), "invalid comparison")

    selection = select(plan, case, streams)
    chosen = next(r["method"] for r in selection if r["chosen"])
    low, high = plan["band"]
    family, n, _ = CHALLENGE["cases"][case]
    rng = np.random.default_rng(seed_for(plan["seed"], family, n, "kci-paired"))
    rx = samples(rng, plan["bootstrap"], counts["reference"])
    estimates, contrasts, eligible = [], [], {}
    for split in SPLITS[1:]:
        ix = samples(rng, plan["bootstrap"], counts[split])
        draws, flags = {}, {}
        for method in methods:
            stats, draws[method] = evaluate(streams[method, split], streams[method, "reference"],
                                            ix, rx, plan["alpha"])
            for mode in MODES:
                complete = draws[method][mode] is not None
                if split == "null":
                    eligible[method, mode] = complete and low <= stats[mode + "_rate"] <= high
                flags[method, mode] = complete and eligible[method, mode]
                stats[mode + "_eligible"] = flags[method, mode]
            estimates.append(dict(case=case, method=method, split=split, chosen=method == chosen, **stats))
        for method, control in pairs:
            row = dict(case=case, method=method, control=control, split=split, chosen=method == chosen,
                       control_chosen=control == chosen)
            for mode in MODES:
                a, b = draws[method][mode], draws[control][mode]
                diff = a - b if a is not None and b is not None else None
                row.update(interval(diff, mode + "_diff"))
                row[mode + "_eligible"] = flags[method, mode] and flags[control, mode]
            contrasts.append(row)
    return dict(rates=estimates, paired=contrasts, selection=selection)
