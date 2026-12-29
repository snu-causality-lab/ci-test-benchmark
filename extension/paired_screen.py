"""Compare the same descriptive cutoffs on both five-dimension null panels."""
import argparse
import csv
import json
from pathlib import Path

from scipy.stats import beta

from extension.challenge import ROOT, check
from extension.kci_dimension import digest
from extension.kci_dimension_summary import write

DIMS = [2, 3, 20, 50, 100]
ORIGINAL = "sign-dimensions"
NEW = "sign-defaults"


def interval(k, n=2000):
    """Two-sided exact binomial interval with 95% simultaneous coverage across 90 rates."""
    q = .05/(2*90)
    return (beta.ppf(q, k, n-k+1) if k else 0., beta.isf(q, k+1, n-k) if k < n else 1.)


def classification(c, r):
    low, high = interval(c)
    lower, _ = interval(r)
    return dict(cancellation=c/2000, reinforcement=r/2000, matches=50 <= c <= 150 and r > 200,
                cancellation_low=low, cancellation_high=high, reinforcement_low=lower,
                bounds_inside=low >= .025 and high <= .075 and lower > .10)


def pairs(panel):
    directory = ROOT/"results"/panel
    plan = ROOT/"suites"/(panel+".json")
    meta = json.loads((directory/"summary.json").read_text())
    check(digest(plan) == meta["manifest"] and digest(directory/"rates.csv") == meta["tables"]["rates.csv"],
          "changed sign panel")
    methods = json.loads(plan.read_text())["methods"]
    pending = {(m, d, i) for m in methods for d in DIMS for i in (0, 1)}
    values = {}
    with (directory/"rates.csv").open() as f:
        for row in csv.DictReader(f):
            key = row["method"], int(row["dz"]), int(row["case"])
            k = int(row["rejections"])
            check(key in pending and row["design"] == ("cancellation", "reinforcement")[key[2]]
                  and int(row["scheduled"]) == int(row["completed"]) == 2000
                  and 0 <= k <= 2000 and float(row["rate"]) == k/2000, "incomplete comparison")
            values[key] = k
            pending.remove(key)
    check(not pending, "missing rows")
    return [dict(method=m, dz=d, panel=panel, **classification(values[m, d, 0], values[m, d, 1]))
            for m in methods for d in DIMS]


def main(out):
    rows = pairs(ORIGINAL)+pairs(NEW)
    check(len({r["method"] for r in rows}) == 9, "unexpected method list")
    sensitivity = []
    for lo, hi in ((.025, .075), (.02, .08), (.01, .09)):
        for threshold in (.075, .10, .15):
            sel = [r for r in rows if lo <= r["cancellation"] <= hi]
            hits = [r for r in sel if r["reinforcement"] > threshold]
            sensitivity.append(dict(low=lo, high=hi, above=threshold, eligible=len(sel), matches=len(hits),
                                    configurations=" ".join(sorted({r["method"] for r in hits}))))
    out.mkdir(parents=True)
    write(out/"pairs.csv", rows)
    write(out/"thresholds.csv", sensitivity)
    print([r for r in rows if r["matches"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
