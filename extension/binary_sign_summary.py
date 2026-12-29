"""Verify and summarize the binary sign shards or replay their compact trial CSV."""

import argparse
from collections import Counter
import csv
import gzip
import io
import json
from math import atanh, erfc, isfinite, sqrt
from pathlib import Path
import re

import numpy as np

from ci_benchmark.ffci_adapter import TETRAD_SHA256
from ci_benchmark.gfcm_adapter import GFCM_REVISION
from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import binary_sign as study
from extension.binary_sign import PLAN, check, digest
from extension.check_challenge import matrix_digest, rng_for
from extension.check_nulls import g2


def reconstruct(design, rep):
    """Generate the nominal endpoints directly from independent normal draws."""
    n, d = PLAN["n"], PLAN["dz"]
    key = PLAN["seed"], "binary", n, "null", rep
    z = rng_for("covariates", *key).integers(0, 2, size=n * d).reshape(d, n).T.astype(float)
    noise = rng_for("innovations", *key)
    a, b = 2 * z[:, 0] - 1, 2 * z[:, 1] - 1
    coefficient = {"cancellation": .5, "reinforcement": -.5}[design]
    x = (noise.standard_normal(n) > -.6 * a + .3 * b).astype(float)
    y = (noise.standard_normal(n) > -.3 * a - coefficient * b).astype(float)
    return x, y, z


def marginal(x, y):
    """Fisher's transform of the phi coefficient of the 2 by 2 table."""
    n, sx, sy = len(x), x.sum(), y.sum()
    r = abs(n * (x @ y) - sx * sy) / sqrt(sx * sy * (n - sx) * (n - sy))
    return 0. if r >= 1 else erfc(atanh(r) * sqrt((n - 3) / 2))


def records(raw):
    starts = study.schedule()
    if raw.is_dir():
        paths = [raw / f"{i:04d}.csv" for i in range(len(starts))]
        check(set(raw.iterdir()) == set(paths), "unexpected or missing binary shards")
    else:
        paths = [raw]
    for j, path in enumerate(paths):
        opener = open if raw.is_dir() else gzip.open
        with opener(path, "rt", encoding="ascii", newline="") as stream:
            reader = csv.DictReader(stream)
            check(tuple(reader.fieldnames) == study.FIELDS, "wrong columns")
            for row in reader:
                check(None not in row and None not in row.values(), "incomplete or extra fields")
                if raw.is_dir():
                    check(starts[j] <= int(row["rep"]) < starts[j] + PLAN["block"], "misplaced replicate")
                yield row


def read(raw):
    expected = {(r, d, m) for r in range(PLAN["replicates"]) for d in PLAN["cases"] for m in PLAN["methods"]}
    source, runtime = study.source(), None
    hashes, saved, failures, numerical = {}, {}, Counter(), Counter()
    for row in records(raw):
        rep, design, m = key = int(row["rep"]), row["design"], row["method"]
        check(key in expected, "duplicate or unexpected trial")
        expected.remove(key)
        versions = tuple(row[k] for k in ("python", *study.PACKAGES))
        check(all(re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", v) for v in versions), "invalid software version")
        check(versions[-1] == "1.6.0" and (runtime is None or runtime == versions), "different runtime versions")
        runtime = versions
        check(row["source_sha256"] == source, "different binary sign runner")
        seed = study.method_seed(m, rep)
        check(int(row["method_seed"]) == seed, "unpaired method seed")
        if (rep, design) not in hashes:
            hashes[rep, design] = matrix_digest(reconstruct(design, rep))
        h = hashes[rep, design]
        check(h == row["data_sha256"], "binary sample mismatch")
        status, p = row["status"], None
        if status == "ok":
            p = float(row["p"])
            check(0 <= p <= 1, "invalid p-value")
            if m in ("fisher_none", "g2_stratified_asymptotic"):
                x, y, z = reconstruct(design, rep)
                q = marginal(x, y) if m == "fisher_none" else g2(x, y, z)
                check(abs(p - q) < 1e-10 and (p <= PLAN["alpha"]) == (q <= PLAN["alpha"]),
                      f"independent p-value mismatch at {key}")
                numerical[m] += 1
            if m == "g2_stratified_perm":
                check(p >= 1 / 200 and abs(200 * p - round(200 * p)) < 1e-10, "invalid permutation grid")
        else:
            check(status in study.FAILURES and row["p"] == "", "invalid failure")
            failures[status] += 1
        costs = tuple(float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib"))
        warnings = int(row["warnings"])
        check(all(isfinite(v) and v >= 0 for v in costs) and warnings >= 0, "invalid measurements")
        # Rebuild each column from validated values. No source row or error text is copied verbatim.
        saved[key] = dict(zip(study.FIELDS, (*key, seed, h, status, p, *costs, warnings, source, *versions),
                              strict=True))
    check(not expected and len(hashes) == len(set(hashes.values())), "missing trial or repeated matrix")
    receipt = dict(source=source, datasets=len(hashes), trials=len(saved), failures=failures,
                   numerical_checks=numerical, versions=dict(zip(("python", *study.PACKAGES), runtime, strict=True)),
                   gfcm_revision=GFCM_REVISION, tetrad_sha256=TETRAD_SHA256)
    return saved, receipt


def paired(reinforcement, cancellation, ix):
    valid = np.isfinite(reinforcement) & np.isfinite(cancellation)
    result = dict(scheduled=len(valid), complete_pairs=valid.sum(), reinforcement_only=None, cancellation_only=None,
                  diff=None, diff_lo=None, diff_hi=None)
    if valid.all():
        scores = (reinforcement <= PLAN["alpha"]).astype(np.int8) - (cancellation <= PLAN["alpha"])
        lo, hi = np.quantile(scores[ix].mean(axis=1), [.025, .975])
        result.update(reinforcement_only=np.count_nonzero(scores == 1), cancellation_only=np.count_nonzero(scores == -1),
                      diff=scores.mean(), diff_lo=lo, diff_hi=hi)
    return result


def tables(saved):
    n = PLAN["replicates"]
    rng = np.random.default_rng(seed_for(PLAN["seed"], "binary", "null", "paired"))
    ix = rng.integers(n, size=(PLAN["bootstrap"], n))
    rates, contrasts = [], []
    for m in PLAN["methods"]:
        streams = {}
        for design in PLAN["cases"]:
            rows = [saved[r, design, m] for r in range(n)]
            p = streams[design] = np.asarray([r["p"] for r in rows], dtype=float)
            valid, k = np.isfinite(p).sum(), np.count_nonzero(p <= PLAN["alpha"])
            lo, hi = wilson(k, valid)
            wall, cpu, rss, warnings = ([r[name] for r in rows] for name in ("wall_s", "cpu_s", "peak_mib", "warnings"))
            rates.append(dict(design=design, method=m, scheduled=n, completed=valid, failures=n - valid,
                              rejections=k, rate=k / valid if valid else None, rate_lo=lo, rate_hi=hi,
                              worst_low=k / n, worst_high=(k + n - valid) / n, median_wall_s=np.median(wall),
                              median_cpu_s=np.median(cpu), total_cpu_s=sum(cpu), peak_worker_mib=max(rss),
                              warned_calls=np.count_nonzero(warnings), warnings=sum(warnings)))
        contrasts.append(dict(method=m, **paired(streams["reinforcement"], streams["cancellation"], ix)))
    return rates, contrasts


def write(stream, fields, rows):
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def summarize(raw, output):
    check(not output.exists(), "use a fresh output directory")
    saved, receipt = read(raw)
    rates, contrasts = tables(saved)
    output.mkdir(parents=True, exist_ok=False)
    archive = output / "trials.csv.gz"
    with archive.open("xb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as packed:
        with io.TextIOWrapper(packed, encoding="ascii", newline="") as text:
            write(text, study.FIELDS, (saved[key] for key in sorted(saved)))
    hashes = {}
    for name, rows in (("rates.csv", rates), ("contrasts.csv", contrasts)):
        path = output / name
        with path.open("x", encoding="ascii", newline="") as stream:
            write(stream, list(rows[0]), rows)
        hashes[name] = digest(path)
    receipt.update(manifest=digest(study.MANIFEST), summary=digest(Path(__file__)), tables=hashes,
                   helpers={p: digest(study.ROOT / "extension" / p) for p in ("check_challenge.py", "check_nulls.py")},
                   archive_sha256=digest(archive))
    with (output / "summary.json").open("x") as stream:
        stream.write(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(receipt["datasets"], receipt["trials"], receipt["failures"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output)
