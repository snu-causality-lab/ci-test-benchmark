"""Score held-out null calibration of each fitted network's fixed CI bank."""

import argparse
from dataclasses import dataclass
import csv
import json
import math
from pathlib import Path

from extension.summarize_networks import check_raw, digest, load_truth, require


@dataclass(frozen=True)
class Boundary:
    cutoff: float
    fraction: float
    below: int
    tied: int


def threshold(p_values, alpha):
    """Return the smallest empirical cutoff that can attain the target rate."""
    valid = sorted(p for p in p_values if p is not None)
    if not valid:
        return None
    required = alpha * len(valid)
    cut = valid[math.ceil(required) - 1]
    below = sum(p < cut for p in valid)
    tied = sum(p == cut for p in valid)
    return Boundary(cut, (required - below) / tied, below, tied)


@dataclass(frozen=True)
class Outcomes:
    scheduled: int
    valid: int
    native: int
    calibrated: float | None


def evaluate(p_values, alpha, boundary):
    valid = [p for p in p_values if p is not None]
    recalibrated = None
    if boundary is not None:
        below = sum(p < boundary.cutoff for p in valid)
        tied = sum(p == boundary.cutoff for p in valid)
        recalibrated = below + boundary.fraction * tied
    return Outcomes(len(p_values), len(valid), sum(p <= alpha for p in valid), recalibrated)


def combine(a, b):
    """Pool the two disjoint evaluation halves under their own cutoffs."""
    calibrated = None
    if a.calibrated is not None and b.calibrated is not None:
        calibrated = a.calibrated + b.calibrated
    return Outcomes(a.scheduled + b.scheduled, a.valid + b.valid, a.native + b.native, calibrated)


def describe(label, outcome):
    scheduled, valid = outcome.scheduled, outcome.valid
    fields = {
        f"{label}_scheduled": scheduled,
        f"{label}_valid": valid,
        f"{label}_failed": scheduled - valid,
    }
    for mode in ("native", "calibrated"):
        count = getattr(outcome, mode)
        fields[f"{mode}_{label}_rejections"] = count
        fields[f"{mode}_{label}_valid_rate"] = count / valid if count is not None and valid else None
        fields[f"{mode}_{label}_missing_low"] = count / scheduled if count is not None and scheduled else None
        fields[f"{mode}_{label}_missing_high"] = (
            (count + scheduled - valid) / scheduled if count is not None and scheduled else None
        )
    return fields


def calibration_rows(meta, rows, alpha):
    """Fit to reference nulls from one half, then evaluate every query in the other."""
    outcomes = []
    for parity in (0, 1):
        ref = [p for row in rows[parity::2] for p in row["null_p"]]
        evaluation = rows[1 - parity::2]
        boundary = threshold(ref, alpha)
        null = evaluate([p for row in evaluation for p in row["null_p"]], alpha, boundary)
        alt = evaluate([p for row in evaluation for p in row["alt_p"]], alpha, boundary)
        outcomes.append((null, alt))
        yield dict(
            meta, split="even_to_odd" if parity == 0 else "odd_to_even",
            reference_null_scheduled=len(ref), reference_null_valid=sum(p is not None for p in ref),
            cutoff=boundary.cutoff if boundary else None,
            tie_fraction=boundary.fraction if boundary else None,
            reference_below_cutoff=boundary.below if boundary else None,
            reference_at_cutoff=boundary.tied if boundary else None,
            calibration_available=boundary is not None,
            **describe("type_i", null), **describe("power", alt),
        )
    null = combine(outcomes[0][0], outcomes[1][0])
    alt = combine(outcomes[0][1], outcomes[1][1])
    yield dict(meta, split="cross_fitted", calibration_available=null.calibrated is not None,
               **describe("type_i", null), **describe("power", alt))


def run(plan_file, truth_dir, raw_dir, dest):
    require(not dest.exists(), "use a fresh calibration destination")
    plan = json.loads(plan_file.read_text())
    alpha = plan["alpha"]
    require(0 < alpha < 1, "require alpha in (0,1)")
    require(plan["replicates"] >= 2 and plan["replicates"] % 2 == 0,
            "calibration uses two equal, nonempty splits of each dataset group")
    plan_hash = digest(plan_file)
    designs = load_truth(plan, truth_dir)
    groups, _, _, receipt = check_raw(plan, plan_hash, raw_dir, designs, keep_fixed_p=True)
    table = []
    for case in plan["cases"]:
        name, panel = case["id"], case["panel"]
        for n in plan["n"]:
            for method in plan["panels"][panel]:
                meta = dict(case=name, panel=panel, n=n, method=method)
                table.extend(calibration_rows(meta, groups[name, n, method], alpha))
    fieldnames = list(dict.fromkeys(k for row in table for k in row))
    dest.mkdir(parents=True)
    csv_file = dest / "calibration.csv"
    with csv_file.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    receipt.update(plan_sha256=plan_hash, calibration_code_sha256=digest(Path(__file__)),
                   validation_code_sha256=digest(Path(__file__).with_name("summarize_networks.py")),
                   truth_hashes={name: d["sha256"] for name, d in designs.items()},
                   alpha=alpha, rows=len(table),
                   undefined_split_rows=sum(not r["calibration_available"] for r in table),
                   calibration_sha256=digest(csv_file))
    (dest / "calibration.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("plan", "truth", "raw", "destination"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    run(args.plan, args.truth, args.raw, args.destination)
