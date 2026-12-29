"""Verify the original sign archive, match draws, and estimate paired changes in rejection."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import sign_extension as study
from extension.challenge import check
from extension.check_kci_controls import shards
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.sign_extension import PLAN


def prior_hashes(raw):
    """Read a single method per draw after checking every shard against v2.2."""
    record = json.loads(study.PRIOR.read_bytes())
    hashes = {}
    for path in shards(raw, record):
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["method"] == "fisher_all" and row["case"] in ("0", "1"):
                    key = int(row["case"]), row["split"], int(row["rep"])
                    check(key not in hashes, "duplicate original trial")
                    hashes[key] = row["data_sha256"]
    check(len(hashes) == len(set(hashes.values())) == 8000, "incomplete original records")
    return hashes


def trial(row, split, remaining, hashes):
    i, method, rep = int(row["case"]), row["method"], int(row["rep"])
    check(row["split"] == split and (i, method, rep) in remaining, "unexpected or duplicate trial")
    check(hashes[i, split, rep] == row["data_sha256"], "data differ from original sign experiment")
    check(study.method_seed(method, split, rep) == int(row["method_seed"]), "different method seed")
    remaining.remove((i, method, rep))
    if row["status"] == "ok":
        p = float(row["p"])
        check(0 <= p <= 1, "bad p-value")
    else:
        check(row["status"] in ("FloatingPointError", "ArithmeticError", "LinAlgError", "OverflowError",
                                "ZeroDivisionError", "ValueError", "RuntimeError") and not row["p"], "bad failure")
        p = np.nan
    cost = [float(row[k]) for k in ("wall_s", "cpu_s", "peak_mib")]
    cost.extend(int(row[k]) for k in ("warnings", "convergence"))
    check(np.isfinite(cost).all() and min(cost) >= 0 and cost[3] >= cost[4], "invalid resources")
    return p, cost


def read(raw, original):
    tasks = study.schedule()
    expected = {raw / f"{j:04d}.{suffix}" for j in range(len(tasks)) for suffix in ("csv", "json")}
    check(set(raw.iterdir()) == expected, "unexpected or missing shards")
    hashes = prior_hashes(original)
    streams = {(i, split, m): np.full(n, np.nan) for i in range(2) for split, n in PLAN["counts"].items()
               for m in PLAN["methods"]}
    source, ordered, metadata = study.source(), sha256(), sha256()
    costs, failures, hosts, versions = defaultdict(list), Counter(), Counter(), {}
    for j, (split, start) in enumerate(tasks):
        path = raw / f"{j:04d}.csv"
        sidecar = path.with_suffix(".json")
        meta = json.loads(sidecar.read_bytes())
        check(meta["source"] == source and meta["mode"] == "sign-extension" and meta["task"] == [split, start]
              and meta["sha256"] == digest(path), "inconsistent shard")
        check(all(meta["packages"][name] == pin for name, pin in PLAN["packages"].items()), "wrong package")
        for name in ("python", "packages"):
            check(versions.setdefault(name, meta[name]) == meta[name], "inconsistent versions")
        hosts[meta["host"]] += 1
        ordered.update(bytes.fromhex(meta["sha256"]))
        metadata.update(bytes.fromhex(digest(sidecar)))
        remaining = {(i, m, r) for i in range(2) for m in PLAN["methods"]
                     for r in range(start, start + PLAN["block"])}
        with path.open(newline="") as stream:
            rows = csv.DictReader(stream)
            check(tuple(rows.fieldnames) == study.HEADER, "wrong columns")
            for row in rows:
                p, cost = trial(row, split, remaining, hashes)
                key = int(row["case"]), split, row["method"]
                streams[key][int(row["rep"])] = p
                costs[key].append(cost)
                if row["status"] != "ok":
                    failures[row["status"]] += 1
        check(not remaining, "missing trial")
    record = dict(ordered_sha256=ordered.hexdigest(), metadata_sha256=metadata.hexdigest(), source=source,
                  original_receipt_sha256=digest(study.PRIOR), matched_datasets=len(hashes), shards=len(tasks),
                  trials=sum(map(len, costs.values())), failures=failures, versions=versions, hosts=hosts)
    check(record["trials"] == 32000, "incorrect workload")
    return streams, costs, record


def contrast(arms, ix):
    """Use the same bootstrap indices for every term, including both GCM differences."""
    check(len(arms) in (2, 4), "expected two or four paired streams")
    row = dict(left_only=None, right_only=None, diff=None, diff_lo=None, diff_hi=None, discordance_upper=None)
    if not np.isfinite(arms).all():
        return row
    a, b, *rest = [(p <= PLAN["alpha"]).astype(np.int8) for p in arms]
    delta = a - b
    if rest:
        delta -= rest[0] - rest[1]
    else:
        row.update(left_only=np.count_nonzero(delta == 1), right_only=np.count_nonzero(delta == -1))
        if not delta.any():
            row["discordance_upper"] = 1 - .05**(1 / len(delta))
    lo, hi = np.quantile(delta[ix].mean(1), [.025, .975])
    return dict(row, diff=delta.mean(), diff_lo=lo, diff_hi=hi)


def comparisons(streams, split):
    rng = np.random.default_rng(seed_for(PLAN["seed"], "linear", split, "paired"))
    n = PLAN["counts"][split]
    ix = rng.integers(n, size=(PLAN["bootstrap"], n))
    krr, ols = "gcm_krr", "gcm_linear"
    pairs = [("sign", (1, m), (0, m)) for m in PLAN["methods"]]
    pairs.extend(("method", (i, krr), (i, ols)) for i in range(2))
    pairs.append(("interaction", (1, krr), (1, ols), (0, krr), (0, ols)))
    for name, (i, m), (j, other), *extra in pairs:
        arms = [streams[c, split, method] for c, method in ((i, m), (j, other), *extra)]
        stats = contrast(arms, ix)
        below = within = None
        if name == "sign" and m == krr and split == "null" and stats["diff"] is not None:
            below = stats["diff_hi"] < PLAN["sign_margin"]
            within = below and stats["diff_lo"] > -PLAN["sign_margin"]
        yield dict(split=split, contrast=name, left_design=PLAN["cases"][i],
                   right_design=PLAN["cases"][0 if extra else j], left_method=m, right_method=other,
                   scheduled=n, complete_pairs=np.isfinite(arms).all(0).sum(), **stats,
                   upper_below_margin=below, inside_margin=within)


def summarize(raw, original, output):
    check(not output.exists(), "use a fresh output directory")
    streams, costs, record = read(raw, original)
    rates, contrasts = [], []
    for split, n in PLAN["counts"].items():
        for i, design in enumerate(PLAN["cases"]):
            for method in PLAN["methods"]:
                key = i, split, method
                p = streams[key]
                valid, k = np.isfinite(p).sum(), np.count_nonzero(p <= PLAN["alpha"])
                lo, hi = wilson(k, valid)
                rates.append(dict(case=i, design=design, method=method, split=split, scheduled=n,
                                  completed=valid, failures=n - valid, rejections=k, rate=k / valid if valid else None,
                                  rate_lo=lo, rate_hi=hi, worst_low=k / n, worst_high=(k + n - valid) / n,
                                  **resources(costs[key])))
        contrasts.extend(comparisons(streams, split))
    output.mkdir(parents=True, exist_ok=False)
    tables = {}
    for name, rows in (("rates.csv", rates), ("contrasts.csv", contrasts)):
        write(output / name, rows)
        tables[name] = digest(output / name)
    record.update(manifest=digest(study.MANIFEST), summary=digest(Path(__file__)), tables=tables,
                  helpers={p: digest(study.ROOT / "extension" / p)
                           for p in ("kci_dimension_summary.py", "check_kci_controls.py")})
    with (output / "summary.json").open("x") as stream:
        stream.write(json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(record["matched_datasets"], record["trials"], record["failures"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.original, args.output)
