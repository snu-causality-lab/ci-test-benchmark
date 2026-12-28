"""Recompute dense KCI probes and compare the baseline to v2.0.0 trial records."""

import argparse
from collections import Counter
import csv
from hashlib import blake2b, sha256
import json
from pathlib import Path

import numpy as np
from scipy.linalg import eigvalsh
from scipy.spatial.distance import cdist
from scipy.special import gammaincc

from extension.check_challenge import ROOT, MANIFEST, digest, matrix_digest, reconstruct, require, schedule


GRID = ROOT / "suites/kci-dimension.json"
PROBES = ("null", "local_3")


def reference_product(data, ridge, joint_weight, bandwidth):
    """Center explicitly and apply the ridge filter in the eigenbasis of Kz."""
    x, y, z = data
    h = np.eye(len(x)) - 1 / len(x)

    def distances(a):
        a = (a - a.mean(axis=0)) / a.std(axis=0)
        return cdist(a, a, "sqeuclidean")

    def gram(d, multiplier=1.):
        sigma2 = multiplier**2 * np.median(d[d > 0])
        return h @ np.exp(-d / (2 * sigma2)) @ h

    zdist = distances(z)
    joint = gram(distances(x[:, None]) + joint_weight**2 * zdist)
    response = gram(distances(y[:, None]))
    values, vectors = np.linalg.eigh(gram(zdist, bandwidth))
    shrink = (vectors / (1 + values / ridge)) @ vectors.T
    a, b = shrink @ joint @ shrink, shrink @ response @ shrink
    return np.trace(a @ b), a * b


def gamma_tail(statistic, product):
    mean, variance = np.trace(product), 2 * np.linalg.norm(product)**2
    return gammaincc(mean**2 / variance, statistic * mean / variance)


def spectral_tail(statistic, product, squares):
    weights = eigvalsh((product + product.T) / 2).clip(min=0)
    draws = np.einsum("ij,j->i", squares, weights)
    return (1 + np.count_nonzero(draws >= statistic)) / (1 + len(draws))


def compare(p, expected, alpha, atol, key):
    delta = abs(p - expected)
    require(0 <= p <= 1 and 0 <= expected <= 1 and delta <= atol, f"p-value changed at {key}")
    require((p <= alpha) == (expected <= alpha), f"decision changed at {key}")
    return float(delta)


def compare_baseline(baseline, original, plan, cases):
    """Check all reference, null and alternative draws against the pinned v2 shards."""
    receipt = ROOT / "results/challenge-v2/summary.json"
    checksums = json.loads(receipt.read_bytes())["shards"]
    remaining = baseline.copy()
    errors, counts = [], Counter()
    expected = {(case, split, rep) for case in cases for split in ("reference", "null", *plan["effects"])
                for rep in range(plan["reference"] if split == "reference" else plan["evaluation"])}
    require(set(remaining) == expected, "incomplete baseline grid")
    for index, (case, _) in enumerate(schedule(plan)):
        if case not in cases:
            continue
        path = original / f"{index:04d}.csv"
        require(digest(path) == checksums[path.name], f"v2 input changed at {path.name}")
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["method"] != "kci_rbf_median":
                    continue
                key = int(row["case"]), row["split"], int(row["rep"])
                require(key in remaining and row["status"] == "ok", f"unexpected v2 trial at {key}")
                data_hash, p = remaining.pop(key)
                require(data_hash == row["data_sha256"], f"v2 data changed at {key}")
                errors.append(compare(p, float(row["p"]), plan["alpha"], 1e-9, key))
                counts[row["split"]] += 1
    require(not remaining, "unmatched baseline records")
    return dict(v2_receipt_sha256=digest(receipt), draws=len(errors), splits=dict(counts),
                max_abs_difference=max(errors), decision_disagreements=0)


def read_probes(raw, plan):
    dense = {name for name, spec in plan["grid"].items() if spec["mode"] in {"gamma", "spectral"}}
    needed = {(case, split, name) for case in plan["cases"] for split in PROBES for name in dense}
    baseline, probes = {}, {}
    checksum = sha256()
    for path in sorted(raw.glob("*.csv")):
        checksum.update(bytes.fromhex(digest(path)))
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                name, split = row["method"], row["split"]
                if name not in dense or split.startswith("dev_"):
                    continue
                case, rep = int(row["case"]), int(row["rep"])
                if name == "base":
                    key = case, split, rep
                    require(key not in baseline and row["status"] == "ok", f"invalid baseline at {key}")
                    baseline[key] = row["data_sha256"], float(row["p"])
                if rep == 0 and split in PROBES:
                    key = case, split, name
                    require(key in needed and row["status"] == "ok", f"unexpected probe at {key}")
                    needed.remove(key)
                    probes[key] = row["data_sha256"], float(row["p"])
    require(not needed, f"missing probes: {len(needed)}")
    return baseline, probes, checksum.hexdigest()


def verify(raw, output, v2=None):
    plan = json.loads(GRID.read_bytes())
    require(digest(ROOT / MANIFEST) == plan["challenge_sha256"], "challenge manifest changed")
    challenge = json.loads((ROOT / MANIFEST).read_bytes())
    baseline, probes, raw_hash = read_probes(raw, plan)
    errors = {"gamma": [], "spectral": []}
    for case in plan["cases"]:
        family, n, d = spec = challenge["cases"][case]
        for split in PROBES:
            data, _ = reconstruct(spec, split, 0, challenge["seed"], None)
            data_hash = matrix_digest(data)
            keys = [plan["seed"], "spectrum", family, n, split, 0]
            payload = json.dumps(keys, separators=(",", ":")).encode()
            seed = int.from_bytes(blake2b(payload, digest_size=16).digest(), "big")
            squares = np.random.Generator(np.random.PCG64(seed)).standard_normal((plan["spectral_draws"], n))**2
            for spectral, gamma in plan["pairs"]:
                setting = plan["grid"][gamma]
                require(plan["grid"][spectral] == dict(setting, mode="spectral"), "unmatched settings")
                joint_weight, bandwidth = plan["rules"][setting["rule"]]
                if joint_weight == "1/sqrt(d)":
                    joint_weight = 1 / np.sqrt(d)
                stat, product = reference_product(data, setting["ridge"], joint_weight, bandwidth)
                for method, p in ((gamma, gamma_tail(stat, product)),
                                  (spectral, spectral_tail(stat, product, squares))):
                    key = case, split, method
                    recorded_hash, recorded_p = probes.pop(key)
                    require(recorded_hash == data_hash, f"different data at {key}")
                    gap = compare(recorded_p, p, plan["alpha"], 1e-6, key)
                    errors[plan["grid"][method]["mode"]].append(gap)
    require(not probes, "some dense settings were not checked")
    report = dict(manifest_sha256=digest(GRID), checker_sha256=digest(Path(__file__)),
                  raw_ordered_sha256=raw_hash, cases=plan["cases"], splits=list(PROBES), rep=0,
                  checks={k: dict(draws=len(v), max_abs_difference=max(v), decision_disagreements=0)
                          for k, v in errors.items()})
    if v2 is not None:
        report["baseline"] = compare_baseline(baseline, v2, challenge, plan["cases"])
    with output.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--v2", type=Path, help="extracted v2.0.0 challenge-raw directory")
    args = parser.parse_args()
    verify(args.raw, args.output, args.v2)
