"""Rebuild the external-network policy panels from their published calibration table."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path

from extension.common_panel_power import pooled
from extension.network_rank_calibration import (
    NETWORK_PLAN, PANEL_KEYS, PANEL_PLAN, POLICIES, PROFILES, ROOT, load_json, panel_tables,
)
from extension.summarize_networks import digest, require


MANIFEST = "suites/network-rank-calibration.json"
SPLITS = ("even_to_odd", "odd_to_even", "cross_fitted")


def read_calibration(path, plan, receipt):
    require(digest(path) == receipt["tables_sha256"]["calibration.csv"],
            "Calibration table digest mismatch")
    scheduled = {(case["id"], case["panel"], n, method, split)
                 for case in plan["cases"] for n in plan["n"] for method in plan["panels"][case["panel"]]
                 for split in SPLITS}
    seen = {policy: set() for policy in POLICIES}
    rows = {policy: [] for policy in POLICIES}
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            policy = row["policy"]
            row["n"] = int(row["n"])
            key = tuple(row[field] for field in ("case", "panel", "n", "method", "split"))
            require(policy in seen and key in scheduled and key not in seen[policy],
                    f"Unexpected or repeated row: {policy} {key}")
            seen[policy].add(key)
            if row["split"] == "cross_fitted":
                for outcome in ("type_i", "power"):
                    for count in ("scheduled", "valid"):
                        field = f"{outcome}_{count}"
                        row[field] = int(row[field])
                    field = f"calibrated_{outcome}_valid_rate"
                    row[field] = float(row[field]) if row[field] else None
                rows[policy].append(row)
    require(all(keys == scheduled for keys in seen.values()), "Incomplete calibration schedule")
    require(receipt["calibration_rows"] == {policy: len(keys) for policy, keys in seen.items()},
            "Calibration row counts disagree with receipt")
    return rows


def shared_power(panels):
    """Compare power on the intersection of the two policies' retained conditions."""
    def key(row):
        return row["panel"], row["case"], row["n"], row["method"]

    boundary, rank = POLICIES
    rank_cells = {key(row): row for row in panels[rank]["method_cells.csv"]}
    groups = defaultdict(lambda: (defaultdict(list), defaultdict(list)))
    for row in panels[boundary]["method_cells.csv"]:
        other = rank_cells[key(row)]
        require(row["population"] == other["population"], "Policies disagree on a population")
        fractional, inclusive = groups[row["panel"], row["method"]]
        if row["retained"] and other["retained"]:
            fractional[row["population"]].append(row["calibrated_power"])
            inclusive[row["population"]].append(other["calibrated_power"])
    rows = []
    for (panel, method), (fractional, inclusive) in groups.items():
        left, right = pooled(fractional), pooled(inclusive)
        rows.append(dict(
            panel=panel, method=method, shared_conditions=sum(map(len, fractional.values())),
            shared_networks=len(fractional),
            fractional_boundary_power_pct=None if left is None else round(100 * left, 6),
            inclusive_rank_power_pct=None if right is None else round(100 * right, 6),
            inclusive_minus_fractional_pp=None if left is None else round(100 * (right - left), 6),
        ))
    return rows


def csv_bytes(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def run(source, destination, *, root=ROOT):
    require(not destination.exists(), "Use a fresh output directory")
    receipt = load_json(source / "summary.json")
    manifest = root / MANIFEST
    pins = load_json(manifest)["input_sha256"]
    require(receipt["manifest_sha256"] == digest(manifest) and receipt["inputs_sha256"] == pins,
            "Receipt does not match the frozen rank-calibration manifest")
    for path, expected in pins.items():
        require(digest(root / path) == expected, f"Input digest mismatch: {path}")

    plan = load_json(root / NETWORK_PLAN)
    panel_plan = load_json(root / PANEL_PLAN)
    require(receipt["policies"] == list(POLICIES) and receipt["alpha"] == plan["alpha"]
            and receipt["attained_type_i_band"] == panel_plan["attained_type_i_band"],
            "Recorded policies or thresholds do not match the frozen manifests")
    owners = {method: family["slug"] for family in load_json(root / PROFILES)["families"]
              for method in family["ids"]}
    rows = read_calibration(source / "calibration.csv", plan, receipt)
    panels = {policy: panel_tables(rows[policy], plan, panel_plan, owners) for policy in POLICIES}
    tables = {}
    for name in PANEL_KEYS:
        tables[name] = csv_bytes([{"policy": policy, **row} for policy in POLICIES for row in panels[policy][name]])
        require(sha256(tables[name]).hexdigest() == receipt["tables_sha256"][name],
                f"Rebuilt table digest mismatch: {name}")
    tables["shared_power.csv"] = csv_bytes(shared_power(panels))

    destination.mkdir(parents=True)
    for name, content in tables.items():
        with (destination / name).open("xb") as output:
            output.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    run(args.source, args.destination)
