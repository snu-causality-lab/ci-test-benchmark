"""Verify directional rates and paired intervals by counting resampled inclusive ranks."""

from bisect import bisect_right
import csv
from hashlib import blake2b, sha256
import json
from math import isclose
from pathlib import Path
import sys

import numpy as np
from scipy.stats import binomtest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/direction.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def seed(*keys):
    payload = json.dumps(keys, separators=(",", ":")).encode("ascii")
    return int.from_bytes(blake2b(payload, digest_size=16).digest(), "big")


def inputs(raw, base, plan, record):
    streams = {(i, m, s): np.full(240, np.nan) for i in plan["cases"]
               for m in plan["methods"] for s in plan["splits"]}
    todo = {(*key, r) for key in streams for r in range(240)}
    hashes, archive, failures = {}, sha256(), 0
    for path in sorted(raw.glob("*.csv")):
        archive.update(bytes.fromhex(digest(path)))
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                i, m, s, r = int(row["case"]), row["method"], row["split"], int(row["rep"])
                todo.remove((i, m, s, r))
                family, n, _ = base["cases"][i]
                key = "local_3" if s == "negative_3" else s
                require(int(row["method_seed"]) == seed(base["seed"], m, family, n, key, r), "unpaired RNG")
                h = row["data_sha256"]
                require(hashes.setdefault((i, s, r), h) == h, "unpaired datasets")
                if row["status"] == "ok":
                    p = float(row["p"])
                    require(0 <= p <= 1, "invalid p-value")
                    streams[i, m, s][r] = p
                else:
                    require(row["status"] and not row["p"], "wrong failure record")
                    failures += 1
    require(not todo and archive.hexdigest() == record["ordered_sha256"], "incomplete archive")
    require(len(set(hashes.values())) == record["datasets"] == 7680, "unexpected draw count")
    require(failures == sum(record["failures"].values()), "inconsistent failures")
    return streams


def rank_counts(ref, rx, p, ix):
    """Count bootstrap reference multiplicities through the last tied observation."""
    ordered = sorted(ref)
    right = np.array([bisect_right(ordered, x) for x in p])
    # Each column indexes one original reference in increasing order of p.
    positions = np.argsort(np.argsort(ref))
    b, m = rx.shape
    bins = positions[rx] + np.arange(b)[:, None] * m
    weights = np.bincount(bins.ravel(), minlength=b * m).reshape(b, m)
    prefix = np.pad(weights.cumsum(axis=1), ((0, 0), (1, 0)))
    counts = prefix[np.arange(b)[:, None], right[ix]]
    return (20 * (1 + counts) <= 1 + m).sum(axis=1)


def verify_row(actual, expected):
    for name, value in expected.items():
        text = actual[name]
        if value is None:
            ok = not text
        elif isinstance(value, str):
            ok = text == value
        else:
            ok = bool(text) and isclose(float(text), value, rel_tol=0, abs_tol=1e-12)
        require(ok, f"{name}: expected {value}, got {text} in {actual}")


def rates(p, ref, ix, rx):
    valid, complete = np.isfinite(p), np.isfinite(ref).all()
    n, k = len(p), int(valid.sum())
    estimates = dict(scheduled=n, completed=k, valid_reference=int(np.isfinite(ref).sum()))
    draws = {}
    for mode in ("native", "rank"):
        numerator = series = lo = hi = None
        if mode == "native":
            numerator = int(sum(x <= .05 for x in p[valid]))
            if k:
                lo, hi = binomtest(numerator, k).proportion_ci(method="wilson")
            if k == n:
                series = (p[ix] <= .05).sum(axis=1)
        elif complete:
            ordered = sorted(ref)
            numerator = sum(20 * (1 + bisect_right(ordered, x)) <= len(ref) + 1 for x in p[valid])
            if k == n:
                series = rank_counts(ref, rx, p, ix)
                lo, hi = np.percentile(series / n, [2.5, 97.5])
        draws[mode] = series
        estimates.update({mode + "_rejected": numerator,
                          mode + "_rate": numerator / k if numerator is not None and k else None,
                          mode + "_rate_lo": lo, mode + "_rate_hi": hi,
                          mode + "_worst_low": numerator / n if numerator is not None else None,
                          mode + "_worst_high": (numerator + n - k) / n if numerator is not None else None})
    return estimates, draws


def verify(raw, output):
    plan = json.loads(MANIFEST.read_bytes())
    base = json.loads((ROOT / "suites/challenge-v2.json").read_bytes())
    record = json.loads((output / "summary.json").read_bytes())
    require(record["manifest"] == digest(MANIFEST) and base["alpha"] == .05, "changed protocol")
    for name in ("rates.csv", "contrasts.csv"):
        require(digest(output / name) == record["tables"][name], f"changed {name}")
    streams = inputs(raw, base, plan, record)
    results, differences = {}, {}
    plus, minus = "local_3", "negative_3"
    for i in plan["cases"]:
        family, n, dz = base["cases"][i]
        info = dict(family=family, n=n, dz=dz)
        rng = np.random.Generator(np.random.PCG64(seed(base["seed"], family, n, "paired")))
        rx, ix, _, ax = rng.integers(0, 240, size=(4, plan["bootstrap"], 240))
        resampled = {}
        for m in plan["methods"]:
            for s in ("null", plus, minus):
                stats, resampled[m, s] = rates(streams[i, m, s], streams[i, m, "reference"],
                                               ix if s == "null" else ax, rx)
                results[i, m, s] = dict(info, **stats)
        pairs = [("direction", m, plus, m, minus) for m in plan["methods"]]
        pairs.extend(("method", m, s, "fisher_z", s) for m in plan["methods"] if m != "fisher_z"
                     for s in (plus, minus))
        for kind, m, s, other, split in pairs:
            values = dict(info)
            for mode in ("native", "rank"):
                a, b = resampled[m, s][mode], resampled[other, split][mode]
                diff = lo = hi = None
                if a is not None and b is not None:
                    field = mode + "_rejected"
                    diff = (results[i, m, s][field] - results[i, other, split][field]) / 240
                    lo, hi = np.percentile((a - b) / 240, [2.5, 97.5])
                values.update({mode + "_diff": diff, mode + "_diff_lo": lo, mode + "_diff_hi": hi})
            differences[i, kind, m, s, other, split] = values
    require(len(results) == 144 and len(differences) == 128, "unexpected table dimensions")
    for table, fields, expected in (("rates.csv", ("method", "split"), results),
                                    ("contrasts.csv", ("contrast", "left_method", "left_split",
                                                       "right_method", "right_split"), differences)):
        with (output / table).open(newline="") as stream:
            for row in csv.DictReader(stream):
                key = (int(row["case"]), *(row[k] for k in fields))
                verify_row(row, expected.pop(key))
        require(not expected, f"missing rows in {table}")
    return dict(checker_sha256=digest(Path(__file__)), summary_sha256=digest(output / "summary.json"),
                trials=sum(map(len, streams.values())), datasets=record["datasets"], bootstrap=plan["bootstrap"],
                rate_rows=144, contrast_rows=128, rules=["native", "rank"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m extension.direction_check RAW OUTPUT")
    print(json.dumps(verify(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
