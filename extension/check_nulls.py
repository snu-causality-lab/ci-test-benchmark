"""Post hoc numerical checks for the high-dimensional KCI and sparse G² results."""

from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import gammaincc
from scipy.spatial.distance import cdist
from scipy.stats import chi2_contingency

from extension.check_challenge import ROOT, MANIFEST, digest, reconstruct, require


def kci(x, y, z):
    h = np.eye(len(x)) - 1 / len(x)

    def kernel(a):
        a = (a - a.mean(0)) / a.std(0)
        distances = cdist(a, a, "sqeuclidean")
        scale = np.median(distances[distances > 0])
        return h @ np.exp(-distances / (2 * scale)) @ h

    s, u = np.linalg.eigh(kernel(z))
    projection = (u / (1 + s / .001)) @ u.T
    joint = projection @ kernel(np.column_stack((x, z))) @ projection
    response = projection @ kernel(y[:, None]) @ projection
    product = joint * response
    mean = np.trace(product)
    variance = 2 * np.linalg.norm(product)**2
    return gammaincc(mean**2 / variance, np.trace(joint @ response) * mean / variance)


def g2(x, y, z):
    strata = defaultdict(lambda: np.zeros((2, 2), dtype=int))
    for a, b, row in zip(x, y, z, strict=True):
        strata[tuple(row)][int(a), int(b)] += 1
    statistic, df = 0., 0
    for table in strata.values():
        if min(*table.sum(axis=0), *table.sum(axis=1)) > 0:
            statistic += chi2_contingency(table, correction=False, lambda_="log-likelihood").statistic
            df += 1
    return gammaincc(df / 2, statistic / 2) if df else 1.


def verify(raw, destination):
    plan = json.loads((ROOT / MANIFEST).read_bytes())
    expected = json.loads((ROOT / "results/challenge-v2/summary.json").read_bytes())["shards"]
    rows = defaultdict(list)
    methods = {"kci_rbf_median": kci, "g2_stratified_asymptotic": g2}
    for file, value in expected.items():
        require(digest(raw / file) == value, "raw input changed")
        with (raw / file).open() as f:
            for row in csv.DictReader(f):
                method = row["method"]
                if method not in methods or row["split"] != "null":
                    continue
                index = int(row["case"])
                (x, y, z), _ = reconstruct(plan["cases"][index], "null", int(row["rep"]), plan["seed"], None)
                p, q = float(row["p"]), float(methods[method](x, y, z))
                require(abs(p-q) < 1e-7 and (p <= plan["alpha"]) == (q <= plan["alpha"]), "null mismatch")
                rows[index, method].append((p, q))
    require(len(rows) == 14 and all(len(v) == plan["evaluation"] for v in rows.values()), "incomplete null checks")
    result = []
    for (index, method), pairs in sorted(rows.items()):
        p, q = np.asarray(pairs).T
        result.append(dict(case=index, method=method, draws=len(q), rejections=int(sum(q <= plan["alpha"])),
                           max_abs_difference=float(max(abs(p-q))), decision_disagreements=0))
    with destination.open("x") as f:
        json.dump(dict(checker=digest(Path(__file__)), comparisons=result), f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
