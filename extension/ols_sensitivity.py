"""Post hoc scaling of archived OLS GCM statistics on paired sign controls."""

import argparse
import csv
import json
from math import erfc, isclose, sqrt
from pathlib import Path

import numpy as np
from scipy.special import ndtr, ndtri

from ci_benchmark.methods import _linear_residuals
from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension.check_challenge import ROOT, digest, matrix_digest, require
from extension.check_kci_controls import observations, shards
from extension.kci_dimension_summary import write
from extension.sign_extension import MANIFEST, PLAN
from extension.sign_extension_summary import contrast


def rescale(p, n, rank):
    """Recover the magnitude from the lower tail to avoid rounding 1 - p/2 to one."""
    require(0 <= p <= 1 and 0 < rank < n, "invalid p-value or rank")
    return 2 * ndtr(ndtri(p / 2) * sqrt((n - rank) / n))


def checked_scale(data, p, rank):
    residuals, observed = _linear_residuals(*data)
    require(observed == rank == data[2].shape[1] + 1, "unexpected OLS rank")
    products = residuals.prod(axis=1)
    direct = erfc(sqrt((len(products) - rank) / 2) * abs(products.mean()) / products.std())
    scaled = rescale(p, len(products), rank)
    require(isclose(direct, scaled, abs_tol=1e-10, rel_tol=0)
            and (direct <= PLAN["alpha"]) == (scaled <= PLAN["alpha"]), "rescaled answers disagree")
    return scaled


def summarize(trials, indices):
    original, krr, scaled = trials.T
    counts = np.count_nonzero(trials <= PLAN["alpha"], axis=0)
    lo, hi = wilson(int(counts[2]), len(original))
    return dict(draws=len(original), original_ols=counts[0], krr=counts[1], rescaled_ols=counts[2],
                rescaled_rate=counts[2] / len(original), rescaled_lo=lo, rescaled_hi=hi,
                **contrast((krr, scaled), indices))


def run(raw, output):
    require(not output.exists(), "choose a fresh output directory")
    record = json.loads((ROOT / "results/sign-extension/summary.json").read_bytes())
    n, rank = PLAN["n"], PLAN["dz"] + 1
    require(digest(MANIFEST) == record["manifest"] and (n, rank) == (256, 101), "changed design")
    calls = {}
    for path in shards(raw, record):
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["method"] in ("gcm_linear", "gcm_krr"):
                    key = int(row["case"]), row["split"], int(row["rep"]), row["method"]
                    require(key not in calls and row["status"] == "ok", "duplicate or failed trial")
                    calls[key] = row["data_sha256"], float(row["p"])
    rows = []
    for split, count in PLAN["counts"].items():
        rng = np.random.default_rng(seed_for(PLAN["seed"], "linear", split, "paired"))
        indices = rng.integers(count, size=(PLAN["bootstrap"], count))
        for i, design in enumerate(PLAN["cases"]):
            trials = []
            for rep in range(count):
                data = observations(PLAN, design, split, rep)
                a, ols = calls.pop((i, split, rep, "gcm_linear"))
                b, krr = calls.pop((i, split, rep, "gcm_krr"))
                require(a == b == matrix_digest(data) and 0 <= krr <= 1, "mismatched trial")
                trials.append((ols, krr, checked_scale(data, ols, rank)))
            rows.append(dict(split=split, design=design, n=n, rank=rank, **summarize(np.asarray(trials), indices)))
    require(not calls and sum(row["draws"] for row in rows) == record["matched_datasets"], "incomplete replay")
    output.mkdir(parents=True)
    write(output / "ols.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.raw, args.output)
