"""Verify KCI counts, development choices and paired point estimates from raw CSVs."""

import argparse
from bisect import bisect_right
from collections import defaultdict
import csv
from fractions import Fraction
from hashlib import sha256
import json
from math import isclose
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "suites/kci-dimension.json"
CASES = ROOT / "suites/challenge-v2.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_trials(directory, plan, mode, samples):
    spec = plan["gp"] if mode == "gp" else plan
    methods = [spec["name"]] if mode == "gp" else spec["methods"]
    tasks = {(case, split, start) for case in plan["cases"] for split, n in spec["counts"].items()
             for start in range(0, n, spec["block"])}
    trials = defaultdict(list)
    ordered = sha256()
    for path in sorted(directory.glob("*.csv")):
        meta = json.loads(path.with_suffix(".json").read_bytes())
        checksum = digest(path)
        require(meta["mode"] == mode and meta["sha256"] == checksum, f"changed input {path.name}")
        ordered.update(bytes.fromhex(checksum))
        task = tuple(meta["task"])
        require(task in tasks, f"unexpected shard {task}")
        tasks.remove(task)
        case, split, start = task
        expected = {(m, i) for m in methods for i in range(start, start + spec["block"])}
        with path.open() as f:
            for row in csv.DictReader(f):
                m, i = row["method"], int(row["rep"])
                require(int(row["case"]) == case and row["split"] == split and (m, i) in expected,
                        f"off-plan trial {path.name}")
                expected.remove((m, i))
                h = row["data_sha256"]
                require(len(h) == 64 and samples.setdefault((case, split, i), h) == h, "unpaired data")
                p = float(row["p"]) if row["p"] else None
                require((row["status"] == "ok" and p is not None and 0 <= p <= 1)
                        or (row["status"] not in ("", "ok") and p is None), "invalid test response")
                trials[case, m, split].append(p)
        require(not expected, f"incomplete shard {task}")
    require(not tasks, f"missing {mode} shards")
    return trials, ordered.hexdigest()


def decisions(plan, case, trials):
    """Choose by integer rejection counts. Only complete candidates can win."""
    best, winner = -1, None
    rows = {}
    for method in plan["methods"]:
        row = {}
        complete = True
        for split in ("dev_null", "dev_local_3", "dev_localized"):
            p = trials[case, method, split]
            good = [v for v in p if v is not None]
            complete &= len(good) == len(p)
            row[split + "_scheduled"] = len(p)
            row[split + "_completed"] = len(good)
            row[split + "_rejected"] = sum(v <= plan["alpha"] for v in good)
        size = row["dev_null_rejected"] / row["dev_null_completed"] if row["dev_null_completed"] else None
        total = row["dev_local_3_completed"] + row["dev_localized_completed"]
        score = row["dev_local_3_rejected"] + row["dev_localized_rejected"]
        valid = complete and plan["band"][0] <= size <= plan["band"][1]
        if valid and score > best:
            best, winner = score, method
        row.update(eligible=valid, complete=complete, dev_size=size, dev_power=score / total if total else None)
        rows[method] = row
    for m, row in rows.items():
        row.update(chosen=m == (winner or plan["methods"][0]), fallback=winner is None)
    return rows


def estimates(values, reference, alpha):
    good = [v for v in values if v is not None]
    ref = sorted(v for v in reference if v is not None)
    n, k = len(values), len(good)
    stats = dict(scheduled=n, completed=k, valid_reference=len(ref))
    # Use the exact integer count allowed by the inclusive add-one rank.
    limit = Fraction(str(alpha)) * (1 + len(ref)) - 1
    native = sum(p <= alpha for p in good)
    ranked = sum(bisect_right(ref, p) <= limit for p in good) if len(ref) == len(reference) else None
    for mode, hits in (("native", native), ("rank", ranked)):
        stats[mode + "_rejected"] = hits
        stats[mode + "_rate"] = hits / k if k and hits is not None else None
        stats[mode + "_worst_low"] = hits / n if hits is not None else None
        stats[mode + "_worst_high"] = (hits + n - k) / n if hits is not None else None
    return stats


def compare(path, keys, expected):
    remaining = {tuple(map(str, key)): v for key, v in expected.items()}
    with path.open() as f:
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in keys)
            require(key in remaining, f"{path.name} unexpected row {key}")
            for name, value in remaining.pop(key).items():
                actual = row[name]
                if isinstance(value, float):
                    matches = actual and isclose(float(actual), value, rel_tol=0, abs_tol=1e-14)
                else:
                    matches = actual == ("" if value is None else str(value))
                require(matches, f"{path.name} {key} {name}: {actual!r} vs {value!r}")
    require(not remaining, f"{path.name} missing {len(remaining)} rows")


def verify(grid, gp, directory):
    plan = json.loads(PLAN.read_bytes())
    require(digest(CASES) == plan["challenge_sha256"], "challenge manifest changed")
    cases = json.loads(CASES.read_bytes())["cases"]
    inputs = {}
    raw, grid_hash = read_trials(grid, plan, "grid", inputs)
    pilot, gp_hash = read_trials(gp, plan, "gp", inputs)
    require(len(set(inputs.values())) == len(inputs), "duplicated datasets")
    base = plan["methods"][0]
    pairs = {(m, base) for m in plan["methods"][1:]} | set(map(tuple, plan["pairs"]))
    rates, selection, paired, gp_rates = {}, {}, {}, {}
    for c in plan["cases"]:
        family, n, d = cases[c]
        meta = dict(family=family, n=n, dz=d)
        choices = decisions(plan, c, raw)
        for method, choice in choices.items():
            selection[c, method] = dict(meta, **choice)
        for split in ("null", "local_1.5", "local_3", "localized"):
            if split in plan["gp"]["counts"]:
                m = plan["gp"]["name"]
                result = estimates(pilot[c, m, split], pilot[c, m, "reference"], plan["alpha"])
                gp_rates[c, m, split] = dict(meta, **result)
            for m, choice in choices.items():
                result = estimates(raw[c, m, split], raw[c, m, "reference"], plan["alpha"])
                rates[c, m, split] = dict(meta, chosen=choice["chosen"], **result)
                null = rates[c, m, "null"]
                for mode in ("native", "rank"):
                    complete = all(r["completed"] == r["scheduled"] and r[mode + "_rate"] is not None
                                   for r in (result, null))
                    rates[c, m, split][mode + "_eligible"] = (
                        complete and plan["band"][0] <= null[mode + "_rate"] <= plan["band"][1])
            for m, control in pairs:
                a, b = rates[c, m, split], rates[c, control, split]
                row = dict(meta, chosen=a["chosen"], control_chosen=b["chosen"])
                for mode in ("native", "rank"):
                    complete = all(r["completed"] == r["scheduled"] and r[mode + "_rate"] is not None
                                   for r in (a, b))
                    row[mode + "_diff"] = a[mode + "_rate"] - b[mode + "_rate"] if complete else None
                    row[mode + "_eligible"] = a[mode + "_eligible"] and b[mode + "_eligible"]
                paired[c, m, split, control] = row

    common = ("case", "method", "split")
    tables = {"selection": (common[:2], selection), "rates": (common, rates),
              "paired": ((*common, "control"), paired)}
    if (directory / "gp.csv").exists():
        tables["gp"] = common, gp_rates
    for name, (keys, expected) in tables.items():
        compare(directory / (name + ".csv"), keys, expected)
    return dict(checker_sha256=digest(Path(__file__)), manifest_sha256=digest(PLAN),
                grid_ordered_sha256=grid_hash, gp_ordered_sha256=gp_hash,
                grid_trials=sum(map(len, raw.values())), gp_trials=sum(map(len, pilot.values())),
                rows={name: len(rows) for name, (_, rows) in tables.items()},
                tables={name: digest(directory / (name + ".csv")) for name in tables})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("grid", "gp", "directory", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    report = verify(args.grid, args.gp, args.directory)
    with args.output.open("x") as out:
        out.write(json.dumps(report, indent=2) + "\n")
    print(report["rows"])
