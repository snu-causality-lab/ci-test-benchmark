"""Estimate native rejection rates and paired contrasts under the fixed sign change."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import data_digest, seed_for
from extension import kci_controls as research
from extension.challenge import check
from extension.kci_dimension import FIELDS, digest, PLAN as GRID
from extension.kci_dimension_summary import read_trial, resources, write
from extension.kci_controls import PLAN


def read(raw):
    tasks = research.schedule()
    expected = {raw / f"{i:04d}.{ext}" for i in range(len(tasks)) for ext in ("csv", "json")}
    check(set(raw.iterdir()) == expected, "incomplete controls")
    ordered, sidecars, source = sha256(), sha256(), research.source()
    values, costs, hashes = defaultdict(list), defaultdict(list), {}
    failures, hosts, versions = Counter(), Counter(), {}
    for j, task in enumerate(tasks):
        i, split, start = task
        path = raw / f"{j:04d}.csv"
        meta_path = path.with_suffix(".json")
        meta = json.loads(meta_path.read_bytes())
        check(meta["source"] == source and meta["mode"] == "controls" and meta["task"] == list(task)
              and meta["sha256"] == digest(path), "bad controls shard")
        check("causal-learn==" + meta["packages"]["causal-learn"] == GRID["backend"], "wrong backend")
        for name in ("packages", "python"):
            check(versions.setdefault(name, meta[name]) == meta[name], "inconsistent packages")
        hosts[meta["host"]] += 1
        ordered.update(bytes.fromhex(meta["sha256"]))
        sidecars.update(bytes.fromhex(digest(meta_path)))
        reps = range(start, start + PLAN["block"])
        remaining = {(m, k) for k in reps for m in PLAN["methods"]}
        for rep in reps:
            hashes[i, split, rep] = data_digest(*research.draw(i, split, rep))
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
    check(len(unique) == len(hashes), "sample reuse")
    receipt = dict(ordered_sha256=ordered.hexdigest(), metadata_sha256=sidecars.hexdigest(), source=source,
                   datasets=len(unique), trials=sum(map(len, values.values())), shards=len(tasks),
                   versions=versions, hosts=hosts, failures=failures)
    return {k: np.asarray(v) for k, v in values.items()}, costs, receipt


def difference(left, right, ix):
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        return dict.fromkeys(("left_only", "right_only", "diff", "diff_lo", "diff_hi"))
    scores = (left <= PLAN["alpha"]).astype(np.int8) - (right <= PLAN["alpha"])
    lo, hi = np.quantile(scores[ix].mean(axis=1), [.025, .975])
    return dict(left_only=np.count_nonzero(scores == 1), right_only=np.count_nonzero(scores == -1),
                diff=scores.mean(), diff_lo=lo, diff_hi=hi)


def summarize(raw, output):
    values, costs, receipt = read(raw)
    rates, comparisons = [], []
    for split, n in PLAN["counts"].items():
        for i, design in enumerate(PLAN["cases"]):
            stream = "linear" if i < 2 else "curved"
            rng = np.random.default_rng(seed_for(PLAN["seed"], stream, split, "paired"))
            ix = rng.integers(n, size=(PLAN["bootstrap"], n))
            for m in PLAN["methods"]:
                key = i, split, m
                p = values[key]
                valid, k = np.isfinite(p).sum(), np.count_nonzero(p <= PLAN["alpha"])
                lo, hi = wilson(k, valid)
                rates.append(dict(case=i, design=design, method=m, split=split, scheduled=n, completed=valid,
                                  rejections=k, rate=k / valid if valid else None, rate_lo=lo, rate_hi=hi,
                                  worst_low=k / n, worst_high=(k + n - valid) / n, **resources(costs[key])))
                pairs = [(0, m)] if i == 1 else []
                if m != "fisher_none":
                    pairs.append((i, "fisher_none"))
                for j, method in pairs:
                    comparisons.append(dict(left_case=i, right_case=j, left_method=m, right_method=method,
                                            split=split, **difference(p, values[j, split, method], ix)))
    output.mkdir(parents=True, exist_ok=False)
    write(output / "controls.csv", rates)
    write(output / "contrasts.csv", comparisons)
    receipt.update(manifest=digest(research.MANIFEST), summary=digest(Path(__file__)),
                   aggregation=digest(research.study.ROOT / "extension/kci_dimension_summary.py"),
                   table=digest(output / "controls.csv"), contrasts=digest(output / "contrasts.csv"))
    (output / "controls.json").write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(receipt["datasets"], receipt["trials"], receipt["failures"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output)
