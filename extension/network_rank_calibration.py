"""Compare two calibration rules on archived external-network CI p-values."""

import argparse
import csv
import json
from math import isclose
from pathlib import Path

from ci_benchmark.metrics import reference_ranks
from extension.calibrate_networks import Outcomes, calibration_rows, combine, describe
from extension.common_panel_power import PROFILES, Trial, analyze_panel, panel_design, write_csv
from extension.summarize_networks import check_raw, digest, load_truth, require


ROOT = Path(__file__).resolve().parents[1]
NETWORK_PLAN = "suites/networks.json"
PANEL_PLAN = "suites/common-panel-power.json"
ARCHIVE = "results/networks/summary.json"
BASELINE = "results/networks/calibration.csv"
PANEL_BASELINE = "results/common-panel-power"
PANEL_KEYS = {"coverage.csv": ("panel",), "conditions.csv": ("panel", "case", "n"),
              "method_cells.csv": ("panel", "case", "n", "method"), "power.csv": ("panel", "method")}
POLICIES = ("fractional_boundary", "inclusive_rank")
SUITE = "External networks"


def evaluate_ranks(p_values, alpha, reference):
    valid = [p for p in p_values if p is not None]
    calibrated = None if reference is None else int(sum(reference_ranks(reference, valid) <= alpha))
    return Outcomes(len(p_values), len(valid), sum(p <= alpha for p in valid), calibrated)


def rank_rows(meta, rows, alpha):
    """Use a complete opposite-parity null stream and count all ties inclusively."""
    halves = []
    for parity, split in enumerate(("even_to_odd", "odd_to_even")):
        ref = [p for row in rows[parity::2] for p in row["null_p"]]
        valid = sum(p is not None for p in ref)
        reference = ref if valid == len(ref) and valid > 0 else None
        evaluation = rows[1 - parity::2]
        null = evaluate_ranks([p for row in evaluation for p in row["null_p"]], alpha, reference)
        alt = evaluate_ranks([p for row in evaluation for p in row["alt_p"]], alpha, reference)
        halves.append((null, alt))
        yield dict(meta, split=split, reference_null_scheduled=len(ref), reference_null_valid=valid,
                   calibration_available=reference is not None,
                   **describe("type_i", null), **describe("power", alt))

    null = combine(halves[0][0], halves[1][0])
    alt = combine(halves[0][1], halves[1][1])
    yield dict(meta, split="cross_fitted", calibration_available=null.calibrated is not None,
               **describe("type_i", null), **describe("power", alt))


def trials_from_cross_fitted(rows):
    nulls, alts = {}, {}
    for row in rows:
        if row["split"] != "cross_fitted":
            continue
        cell = SUITE, row["case"], row["n"]
        nulls[*cell, row["method"]] = Trial(row["type_i_scheduled"], row["type_i_valid"],
                                           row["calibrated_type_i_valid_rate"])
        alts[*cell, "fixed query bank", None, row["method"]] = Trial(
            row["power_scheduled"], row["power_valid"], row["calibrated_power_valid_rate"])
    return nulls, alts


def panel_tables(rows, network_plan, panel_plan, owners):
    tables = {name: [] for name in PANEL_KEYS}
    trials = trials_from_cross_fitted(rows)
    for spec in panel_plan["panels"]:
        if spec["sources"] != [SUITE]:
            continue
        methods, conditions = panel_design(spec, {SUITE: network_plan}, panel_plan["family_groups"])
        coverage, support, details, power = analyze_panel(
            spec, methods, conditions, owners, trials, panel_plan["attained_type_i_band"])
        for row in power:
            # Whole-guide grades also include standalone suites.
            del row["guide_rating_on_scheduled_conditions"], row["guide_rating_conditions"]
        for name, records in zip(PANEL_KEYS, ([coverage], support, details, power), strict=True):
            tables[name].extend(records)
    return tables


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def same_value(actual, expected):
    if actual is None:
        return expected == ""
    if isinstance(actual, float):
        return expected != "" and isclose(actual, float(expected), rel_tol=1e-12, abs_tol=1e-15)
    return str(actual) == expected


def verify_baseline(rows, baseline, columns, *, external_only=False):
    def key(row):
        return tuple(str(row[col]) for col in columns)

    with baseline.open(encoding="utf-8", newline="") as stream:
        expected = {key(row): row for row in csv.DictReader(stream)
                    if not external_only or row["panel"].startswith("external-")}
    require(len(expected) == len(rows), f"Baseline row count mismatch: {baseline.name}")
    for row in rows:
        item = key(row)
        prior = expected.pop(item)
        for field, value in row.items():
            require(same_value(value, prior[field]), f"Baseline mismatch: {baseline.name} {item} {field}")


def write_calibration(path, rows):
    # Boundary diagnostics are blank for the inclusive rank and the pooled rows.
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(manifest, truth_dir, raw_dir, destination, *, root=ROOT):
    require(not destination.exists(), "Use a fresh output directory")
    pins = load_json(manifest)["input_sha256"]
    required = {NETWORK_PLAN, PANEL_PLAN, PROFILES, ARCHIVE, BASELINE,
                *(f"{PANEL_BASELINE}/{name}" for name in PANEL_KEYS)}
    require(set(pins) == required, "Unexpected frozen inputs")
    for path, expected in pins.items():
        require(digest(root / path) == expected, f"Input hash mismatch: {path}")

    plan = load_json(root / NETWORK_PLAN)
    panel_plan = load_json(root / PANEL_PLAN)
    owners = {method: family["slug"] for family in load_json(root / PROFILES)["families"]
              for method in family["ids"]}
    alpha = plan["alpha"]
    require(0 < alpha < 1 and plan["replicates"] >= 2 and plan["replicates"] % 2 == 0,
            "Expected a probability threshold and two equal nonempty splits")
    designs = load_truth(plan, truth_dir)
    groups, _, _, archive = check_raw(plan, pins[NETWORK_PLAN], raw_dir, designs, keep_fixed_p=True)
    archive.update(plan_sha256=pins[NETWORK_PLAN], truth_hashes={n: d["sha256"] for n, d in designs.items()})
    published = load_json(root / ARCHIVE)
    require(all(published.get(key) == value for key, value in archive.items()),
            "Archived trial and truth hashes disagree with the published receipt")

    by_policy = {policy: [] for policy in POLICIES}
    for case in plan["cases"]:
        name, panel = case["id"], case["panel"]
        for n in plan["n"]:
            for method in plan["panels"][panel]:
                meta = dict(case=name, panel=panel, n=n, method=method)
                rows = groups[name, n, method]
                by_policy["fractional_boundary"].extend(calibration_rows(meta, rows, alpha))
                by_policy["inclusive_rank"].extend(rank_rows(meta, rows, alpha))
    verify_baseline(by_policy["fractional_boundary"], root / BASELINE,
                    ("case", "panel", "n", "method", "split"))

    panels = {policy: panel_tables(rows, plan, panel_plan, owners) for policy, rows in by_policy.items()}
    for name, columns in PANEL_KEYS.items():
        verify_baseline(panels["fractional_boundary"][name], root / PANEL_BASELINE / name, columns,
                        external_only=True)

    destination.mkdir(parents=True)
    write_calibration(destination / "calibration.csv",
                      [{"policy": policy, **row} for policy, rows in by_policy.items() for row in rows])
    for name in PANEL_KEYS:
        write_csv(destination / name,
                  [{"policy": policy, **row} for policy, tables in panels.items() for row in tables[name]])
    sources = ("extension/network_rank_calibration.py", "extension/calibrate_networks.py",
               "extension/summarize_networks.py", "extension/common_panel_power.py",
               "extension/build_method_profiles.py", "ci_benchmark/metrics.py")
    receipt = dict(archive=archive, manifest_sha256=digest(manifest), inputs_sha256=pins,
                   source_sha256={path: digest(root / path) for path in sources}, alpha=alpha,
                   policies=list(POLICIES), attained_type_i_band=panel_plan["attained_type_i_band"],
                   calibration_rows={policy: len(rows) for policy, rows in by_policy.items()},
                   unavailable_halves={policy: sum(row["split"] != "cross_fitted"
                                                   and not row["calibration_available"] for row in rows)
                                       for policy, rows in by_policy.items()},
                   baseline_checks={"calibration_rows": len(by_policy["fractional_boundary"]),
                                    **{name: len(rows) for name, rows in panels["fractional_boundary"].items()}},
                   tables_sha256={name: digest(destination / name) for name in ("calibration.csv", *PANEL_KEYS)})
    (destination / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("manifest", "truth", "raw", "destination"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    run(args.manifest, args.truth, args.raw, args.destination)
