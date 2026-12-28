"""Verify sample separation, then score the fresh KCI replication at nominal five percent."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import challenge, kci_replication as research
from extension.challenge import check
from extension.check_challenge import matrix_digest, reconstruct
from extension.kci_dimension import FIELDS, digest, PLAN as GRID
from extension.kci_dimension_summary import identify, read_trial, resources, write
from extension.kci_replication import PLAN


def prior_records(grid):
    """Inspect the earlier inputs and count Monte Carlo floor ties as a diagnostic."""
    previous, ordered = set(), sha256()
    counts = defaultdict(Counter)
    for path in sorted(grid.glob("*.csv")):
        ordered.update(bytes.fromhex(digest(path)))
        with path.open() as f:
            for row in csv.DictReader(f):
                previous.add(row["data_sha256"])
                if row["method"] == "median_0.001_spectral" and row["split"] == "reference":
                    counts[int(row["case"])][float(row["p"])] += 1
    check(len(previous) == len(GRID["cases"]) * sum(GRID["counts"].values()), "wrong prior data count")
    floor = 1 / (1 + GRID["spectral_draws"])
    return previous, ordered.hexdigest(), {i: c[floor] for i, c in counts.items()}


def read(raw, previous):
    tasks = research.schedule()
    expected = {raw / f"{i:04d}.{ext}" for i in range(len(tasks)) for ext in ("csv", "json")}
    check(set(raw.iterdir()) == expected, "incomplete replication")
    ordered, sidecars, source = sha256(), sha256(), research.source()
    values, costs, hashes = defaultdict(list), defaultdict(list), {}
    failures, hosts, versions = Counter(), Counter(), {}
    for j, task in enumerate(tasks):
        i, split, start = task
        path = raw / f"{j:04d}.csv"
        meta_path = path.with_suffix(".json")
        meta = json.loads(meta_path.read_bytes())
        check(meta["source"] == source and meta["mode"] == "replication" and meta["task"] == list(task)
              and meta["sha256"] == digest(path), "bad replication shard")
        for name in ("packages", "python"):
            check(versions.setdefault(name, meta[name]) == meta[name], "inconsistent packages")
        hosts[meta["host"]] += 1
        ordered.update(bytes.fromhex(meta["sha256"]))
        sidecars.update(bytes.fromhex(digest(meta_path)))
        reps = range(start, start + PLAN["block"])
        remaining = {(m, k) for k in reps for m in PLAN["methods"]}
        for rep in reps:
            data, _ = reconstruct(challenge.PLAN["cases"][i], split, rep, PLAN["seed"], None)
            hashes[i, split, rep] = matrix_digest(data)
        with path.open(newline="") as f:
            rows = csv.DictReader(f)
            check(tuple(rows.fieldnames) == FIELDS, "bad columns")
            for row in rows:
                p, cost = read_trial(row, task, remaining, hashes)
                key = i, split, row["method"]
                check(int(row["rep"]) == len(values[key]), "wrong paired order")
                values[key].append(p)
                costs[key].append(cost)
                if not np.isfinite(p):
                    failures[row["status"]] += 1
        check(not remaining, "incomplete task")
    unique = set(hashes.values())
    check(len(unique) == len(hashes) and previous.isdisjoint(unique), "sample reuse")
    receipt = dict(ordered_sha256=ordered.hexdigest(), metadata_sha256=sidecars.hexdigest(), source=source,
                   datasets=len(unique), trials=sum(map(len, values.values())), shards=len(tasks),
                   versions=versions, hosts=hosts, failures=failures, shared_with_screen=0)
    return values, costs, receipt


def estimate(p, baseline, ix):
    valid = np.isfinite(p).sum()
    reject = p <= PLAN["alpha"]
    k, total = int(reject.sum()), len(p)
    low, high = wilson(k, valid)
    diff = lo = hi = None
    if valid == total and np.isfinite(baseline).all():
        contrast = reject.astype(float) - (baseline <= PLAN["alpha"])
        diff = contrast.mean()
        lo, hi = np.quantile(contrast[ix].mean(1), [.025, .975])
    return dict(scheduled=total, completed=valid, rejections=k, rate=k / valid if valid else None,
                rate_lo=low, rate_hi=high, worst_low=k / total, worst_high=(k + total - valid) / total,
                diff=diff, diff_lo=lo, diff_hi=hi)


def summarize(raw, grid, output):
    previous, checksum, floors = prior_records(grid)
    values, costs, receipt = read(raw, previous)
    rates = []
    low, high = PLAN["band"]
    for i in PLAN["cases"]:
        eligible = {}
        for split, n in PLAN["counts"].items():
            rng = np.random.default_rng(seed_for(PLAN["seed"], i, split, "paired"))
            ix = rng.integers(n, size=(PLAN["bootstrap"], n))
            base = np.asarray(values[i, split, PLAN["methods"][0]])
            for method in PLAN["methods"]:
                key = i, split, method
                stats = estimate(np.asarray(values[key]), base, ix)
                if split == "null":
                    eligible[method] = stats["completed"] == n and low <= stats["rate"] <= high
                rates.append(dict(case=i, **identify(i), method=method, split=split, **stats,
                                  in_band=eligible[method], **resources(costs[key])))
    output.mkdir(parents=True, exist_ok=False)
    table = output / "replication.csv"
    write(table, rates)
    receipt.update(manifest=digest(research.MANIFEST), summary=digest(Path(__file__)), table=digest(table),
                   grid_ordered_sha256=checksum, previous_datasets=len(previous), baseline_spectral_floor=floors)
    (output / "replication.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(receipt["datasets"], receipt["trials"], receipt["failures"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("raw", "grid", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.grid, args.output)
