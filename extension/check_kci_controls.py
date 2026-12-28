"""Check the conditioning controls independently of their runner and summary."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from math import atanh, erfc, sqrt
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from extension.check_challenge import ROOT, digest, matrix_digest, require, rng_for
from extension.check_kci_dimension import compare, gamma_tail, reference_product
from extension.check_kci_tables import compare as check_table


MANIFEST = ROOT / "suites/kci-controls.json"
PREVIOUS = ROOT / "results/kci-dimension"
PROBES = (0, 1000, 1999)


def observations(plan, design, split, rep):
    """Derive both linear arms from the same two innovation vectors."""
    n = plan["n"]
    family = "curved" if design == "curved" else "linear"
    key = plan["seed"], family, n, split, rep
    rng = rng_for("covariates", *key)
    z = np.column_stack([rng.standard_normal(n) for _ in range(plan["dz"])])
    a, b = z[:, 0], z[:, 1]
    noise = rng_for("innovations", *key)
    e, f = noise.standard_normal(n), noise.standard_normal(n)
    rho = {"null": 0., "local_3": 3 / sqrt(n)}[split]
    v = e * rho + f * sqrt(1 - rho**2)
    if design == "curved":
        product = .4 * a * b
        return np.sin(2 * a) + product + e, np.cos(b) + product + v, z
    coefficient = {"cancellation": .5, "reinforcement": -.5}[design]
    return .6 * a - .3 * b + e, .3 * a + coefficient * b + v, z


def fisher(data, d):
    """Read partial correlation from the precision matrix (full-rank designs)."""
    x, y, z = data
    precision = np.linalg.inv(np.cov(np.column_stack((x, y, z[:, :d])), rowvar=False))
    r = -precision[0, 1] / sqrt(precision[0, 0] * precision[1, 1])
    return erfc(abs(atanh(r)) * sqrt((len(x) - d - 3) / 2))


def native_mixture(data):
    """Check the manual width adapter with two automatic kernel fits in the same port."""
    from causallearn.utils.KCI.KCI import KCI_CInd

    class Mixed(KCI_CInd):
        def kernel_matrix(self, *args, **kwargs):
            median = KCI_CInd(est_width="median").kernel_matrix(*args, **kwargs)
            empirical = KCI_CInd(est_width="empirical").kernel_matrix(*args, **kwargs)
            return (*median[:2], *empirical[2:])

    x, y, z = data
    return Mixed(use_gp=False, approx=True).compute_pvalue(x[:, None], y[:, None], z)[0]


def reference(data, probes):
    d = data[2].shape[1]
    for method, width in (("fisher_none", 0), ("fisher_active", 2), ("fisher_all", d)):
        yield method, fisher(data, width), 1e-10
    if probes:
        # Use the registered scientific settings directly, independent of grid lookup.
        for method, ridge, weight, scale in (
                ("base", .001, 1, 1), ("balanced_1_gamma", 1, 1 / sqrt(d), 1),
                ("wide_0.1_gamma", .1, 1, 2), ("balanced_wide_1_gamma", 1, 1 / sqrt(d), 2)):
            yield method, gamma_tail(*reference_product(data, ridge, weight, scale)), 1e-6
        yield "cl_median_xy", native_mixture(data), 1e-6


def shards(directory, record):
    paths = [directory / f"{i:04d}.csv" for i in range(record["shards"])]
    expected = set(paths) | {p.with_suffix(".json") for p in paths}
    require(set(directory.iterdir()) == expected, "unexpected shards")
    for suffix, key in ((".csv", "ordered_sha256"), (".json", "metadata_sha256")):
        h = sha256()
        for path in paths:
            h.update(bytes.fromhex(digest(path.with_suffix(suffix))))
        require(h.hexdigest() == record[key], f"changed {key} in {directory.name}")
    return paths


def prior_hashes(directory, record):
    hashes = set()
    for path in shards(directory, record):
        with path.open(newline="") as f:
            hashes.update(row["data_sha256"] for row in csv.DictReader(f))
    return hashes


def counts(values, alpha):
    complete = [p for p in values if p is not None]
    k, n = sum(p <= alpha for p in complete), len(complete)
    lo, hi = binomtest(k, n).proportion_ci(method="wilson") if n else (None, None)
    return dict(scheduled=len(values), completed=n, rejections=k, rate=k / n if n else None,
                rate_lo=lo, rate_hi=hi)


def read_controls(raw, plan, record, previous):
    """Index p-values by replicate, never by their physical order in a shard."""
    values, errors, seen = defaultdict(dict), defaultdict(list), set()
    todo = {(i, split, j) for i in range(len(plan["cases"])) for split, n in plan["counts"].items()
            for j in range(0, n, plan["block"])}
    for path in shards(raw, record):
        meta = json.loads(path.with_suffix(".json").read_bytes())
        task = tuple(meta["task"])
        require(task in todo and meta["mode"] == "controls" and meta["source"] == record["source"]
                and meta["sha256"] == digest(path), f"invalid shard {path.name}")
        todo.remove(task)
        i, split, start = task
        reps = range(start, start + plan["block"])
        remaining = {(m, j) for m in plan["methods"] for j in reps}
        hashes = {}
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                m, j = row["method"], int(row["rep"])
                require(int(row["case"]) == i and row["split"] == split and (m, j) in remaining,
                        f"unexpected trial in {path.name}")
                remaining.remove((m, j))
                h = row["data_sha256"]
                require(hashes.setdefault(j, h) == h, "unpaired data")
                p = float(row["p"]) if row["p"] else None
                require((row["status"] == "ok" and p is not None and 0 <= p <= 1)
                        or (row["status"] not in ("", "ok") and p is None), "invalid response")
                values[i, m, split][j] = p
        require(not remaining, "incomplete shard")
        for j in reps:
            data = observations(plan, plan["cases"][i], split, j)
            h = matrix_digest(data)
            require(h == hashes[j], f"unexpected sample at {(i, split, j)}")
            require(h not in previous and h not in seen, "reused sample")
            seen.add(h)
            for m, expected, tol in reference(data, j in PROBES):
                key = i, m, split, j
                actual = values[i, m, split][j]
                require(actual is not None, f"missing numerical check at {key}")
                errors[m].append(compare(actual, expected, plan["alpha"], tol, key))
    require(not todo and len(seen) == record["datasets"] and
            sum(map(len, values.values())) == record["trials"], "incomplete controls")
    checks = {m: dict(calls=len(e), max_abs_difference=max(e), decision_disagreements=0)
              for m, e in errors.items()}
    return values, checks


def contrast(left, right, alpha):
    require(left.keys() == right.keys(), "misaligned pairs")
    if None in left.values() or None in right.values():
        return dict(left_only=None, right_only=None, diff=None)
    a = {j for j, p in left.items() if p <= alpha}
    b = {j for j, p in right.items() if p <= alpha}
    return dict(left_only=len(a - b), right_only=len(b - a), diff=(len(a) - len(b)) / len(left))


def verify(raw, grid, replication, tables):
    plan = json.loads(MANIFEST.read_bytes())
    require(version("causal-learn") == "0.1.4.8", "wrong causal-learn version")
    earlier = json.loads((PREVIOUS / "receipt.json").read_bytes())
    repeat = json.loads((PREVIOUS / "replication.json").read_bytes())
    screen = prior_hashes(grid, earlier["grid"])
    fresh = prior_hashes(replication, repeat)
    require(len(screen) == earlier["distinct_datasets"] and len(fresh) == repeat["datasets"]
            and screen.isdisjoint(fresh), "unexpected prior inputs")
    record = json.loads((tables / "controls.json").read_bytes())
    require(record["table"] == digest(tables / "controls.csv") and
            record["contrasts"] == digest(tables / "contrasts.csv"), "changed result files")
    values, checks = read_controls(raw, plan, record, screen | fresh)
    stats = {(i, m, s): dict(design=plan["cases"][i], **counts(v.values(), plan["alpha"]))
             for (i, m, s), v in values.items()}
    check_table(tables / "controls.csv", ("case", "method", "split"), stats)
    pairs = [(1, 0, m, m) for m in plan["methods"]]
    pairs.extend((i, i, m, "fisher_none") for i in range(3) for m in plan["methods"] if m != "fisher_none")
    contrasts = {(a, b, m, k, s): contrast(values[a, m, s], values[b, k, s], plan["alpha"])
                 for a, b, m, k in pairs for s in plan["counts"]}
    keys = ("left_case", "right_case", "left_method", "right_method", "split")
    check_table(tables / "contrasts.csv", keys, contrasts)
    return dict(checker_sha256=digest(Path(__file__)), manifest_sha256=digest(MANIFEST),
                receipt_sha256=digest(tables / "controls.json"), ordered_sha256=record["ordered_sha256"],
                prior_grid=len(screen), prior_replication=len(fresh), shared_with_prior=0,
                datasets=record["datasets"], trials=record["trials"], rate_rows=len(stats),
                contrast_rows=len(contrasts), kci_replicate_indices=PROBES, numerical=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "grid", "replication", "tables", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    report = verify(args.raw, args.grid, args.replication, args.tables)
    with args.output.open("x") as out:
        json.dump(report, out, indent=2, sort_keys=True, allow_nan=False)
        out.write("\n")
    print(report["datasets"], report["trials"], report["rate_rows"])
