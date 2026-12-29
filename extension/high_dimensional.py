"""Compare separate Wilson upper limits for two published CI null designs."""
import argparse
import csv
import json
from pathlib import Path

from ci_benchmark.metrics import wilson
from extension.challenge import ROOT, check
from extension.kci_dimension import digest
from extension.kci_dimension_summary import write

DIMENSIONS = (20, 50, 100)
SHARED = ("fisher_all", "gcm_linear", "gcm_krr", "rcot_causal_learn",
          "balanced_wide_1_gamma", "kci_causal_learn", "cl_median_xy")
ALIASES = {"fisher_z": "fisher_all", "cl_empirical": "kci_causal_learn"}


def read(study, filename="rates.csv"):
    directory = ROOT / "results" / study
    receipt = "receipt.json" if study == "kci-dimension" else "summary.json"
    expected = json.loads((directory / receipt).read_bytes())["tables"][filename]
    check(digest(directory / filename) == expected, f"changed input in {study}")
    with (directory / filename).open(newline="") as source:
        return list(csv.DictReader(source))


def count(rate, n):
    value = round(float(rate) * n)
    check(0 <= value <= n and value / n == float(rate), "invalid rejection rate")
    return value


def compare(panel, d, method, linear, curved, power=None):
    row = dict(panel=panel, dz=d, method=method)
    for name, rejected, n in (("reinforcement", linear, 2000), ("curved", curved, 240)):
        row[name + "_rejections"] = rejected
        row[name + "_total"] = n
        row[name + "_rate"] = rejected / n
        row[name + "_upper"] = float(wilson(rejected, n)[1])
    row["both_upper_at_most_10pct"] = max(row["reinforcement_upper"], row["curved_upper"]) <= .10
    for design in ("cancellation", "reinforcement"):
        key = design + "_power"
        row[key] = float(power[key]) if power else None
    return row


def table():
    curved, linear = {}, {}
    for study in ("challenge-v2", "kci-dimension"):
        for r in read(study):
            d = int(r["dz"])
            if (r["family"], r["n"], r["split"]) != ("curved", "256", "null") or d not in DIMENSIONS:
                continue
            key = d, ALIASES.get(r["method"], r["method"])
            check(key not in curved and r["completed"] == r["scheduled"] == "240", "curved panel changed")
            curved[key] = count(r["native_rate"], 240)
    for r in read("sign-dimensions"):
        d = int(r["dz"])
        if d not in DIMENSIONS or r["design"] != "reinforcement" or r["split"] != "null":
            continue
        key = d, r["method"]
        check(key not in linear and r["completed"] == r["scheduled"] == "2000", "linear panel changed")
        linear[key] = count(r["rate"], 2000)
    check(linear.keys() == {(d, m) for d in DIMENSIONS for m in SHARED}, "incomplete panel")
    rows = [compare("shared", d, m, linear[d, m], curved[d, m]) for d in DIMENSIONS for m in SHARED]
    # Cross the entire four-candidate list for each method with the same two nulls.
    grid = {(int(r["dz"]), r["method"]): int(r["native_rejected"]) for r in read("equal-tuning")
            if r["family"] == "curved" and int(r["dz"]) in DIMENSIONS and r["split"] == "null"
            and r["completed"] == r["scheduled"] == "240"}
    check(len(grid) == 36, "missing curved results")
    for r in read("paired-grid"):
        if r["design"] != "reinforcement":
            continue
        key = int(r["dz"]), r["method"]
        check(key in grid and r["completed"] == r["scheduled"] == "2000", "invalid paired grid")
        rows.append(compare("equal_grid", *key, int(r["rejections"]), grid.pop(key)))
    check(not grid, "missing reinforcement results")
    # The 22 settings were chosen on a separate cancellation panel. Keep their original IDs.
    for r in read("kci-conservative", "overview.csv"):
        method = r["method"]
        key = 100, ALIASES.get(method, method)
        k = count(r["reinforcement_size"], 2000)
        check(r["complete"] == "True" and linear.get(key, k) == k, "inconsistent KCI data")
        rows.append(compare("selected_kci", 100, method, k, curved[key], r))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    write(parser.parse_args().output, table())
