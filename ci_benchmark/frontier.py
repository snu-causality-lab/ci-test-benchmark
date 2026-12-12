"""Describe deployable-method trade-offs at nominal alpha 0.05.

Screen each method on full null and alternative completion and a pointwise
upper endpoint of the two-sided 95% Wilson interval for type-I error.
Among screened methods with comparable cost measurements, compare point
estimates of power and available alternative-profile costs within each
execution mode. This is a descriptive frontier without simultaneous coverage
or tests of dominance.
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from .methods import METHODS
from .metrics import wilson, write_table

ALPHA = 0.05
COST_COLUMNS = ("p50_wall_s", "p95_wall_s", "p50_peak_rss_mib", "p95_peak_rss_mib")


def _nonnegative_cost(value):
    if value in {None, ""}:
        return None
    cost = float(value)
    if not math.isfinite(cost) or cost < 0:
        raise ValueError(f"invalid resource measure {value!r}")
    return cost


def _parse_summary(row):
    attempted, completed, rejected = (
        int(row[key]) for key in ("attempted", "completed", "rejected")
    )
    if not attempted > 0 or not 0 <= rejected <= completed <= attempted:
        raise ValueError("invalid attempted, completed or rejected count")
    statuses = json.loads(row["statuses"])
    if (
        not isinstance(statuses, dict)
        or any(type(n) is not int or n < 0 for n in statuses.values())
        or sum(statuses.values()) != attempted
        or statuses.get("ok", 0) != completed
    ):
        raise ValueError("failure statuses disagree with attempt counts")
    low, high = wilson(rejected, completed)
    return {
        "attempted": attempted,
        "completed": completed,
        "failures": attempted - completed,
        "rejected": rejected,
        "estimate": rejected / completed if completed else None,
        "pointwise_wilson95_low": low,
        "pointwise_wilson95_high": high,
        "all_attempts_low": rejected / attempted,
        "all_attempts_high": (rejected + attempted - completed) / attempted,
        "statuses": json.dumps(statuses, sort_keys=True),
        "execution_mode": row.get("execution_mode") or "unrecorded",
        **{column: _nonnegative_cost(row.get(column)) for column in COST_COLUMNS},
    }


def _index(rows):
    null = defaultdict(dict)
    alternatives = defaultdict(dict)
    for row in rows:
        if row["calibration"] != "nominal" or float(row["alpha"]) != ALPHA:
            continue
        method = row["method"]
        if method not in METHODS:
            raise ValueError(f"unknown method {method!r} in metrics summary")
        if METHODS[method].oracle:
            continue
        case = row["case"]
        strength = float(row["strength"])
        if row["split"] == "null" and row["alternative"] == "null" and strength == 0:
            group = null[case]
        elif (
            row["split"] == "alternative"
            and row["alternative"] != "null"
            and math.isfinite(strength)
        ):
            group = alternatives[(case, row["alternative"], strength)]
        else:
            raise ValueError(f"invalid nominal result group for {case!r}")
        if method in group:
            raise ValueError(f"duplicate nominal result for {case!r}, {method!r}")
        group[method] = _parse_summary(row)

    if {case for case, _, _ in alternatives} != null.keys():
        raise ValueError("nominal null and alternative cases disagree")
    if not alternatives:
        raise ValueError("no nominal alpha 0.05 results for deployable methods")
    return null, alternatives


def _frontier_row(key, method, null, alternative, tolerance):
    case, mechanism, strength = key
    mode = null["execution_mode"]
    if mode != alternative["execution_mode"]:
        mode = "mismatched"
    reasons = []
    for split, summary in (("null", null), ("alternative", alternative)):
        if summary["failures"]:
            reasons.append(f"incomplete_{split}")
    upper = null["pointwise_wilson95_high"]
    if upper is None:
        reasons.append("size_bound_unavailable")
    elif upper > tolerance:
        reasons.append("size_bound_exceeds_tolerance")

    return {
        "case": case,
        "alternative": mechanism,
        "strength": strength,
        "method": method,
        "alpha": ALPHA,
        "execution_mode": mode,
        "type_i": null["estimate"],
        "power": alternative["estimate"],
        "size_tolerance": tolerance,
        "size_bound": "pointwise_two_sided_wilson_95_upper",
        "eligibility_rule": "complete_null_and_alternative_and_upper_size_bound_within_tolerance",
        "eligible": not reasons,
        "ineligibility_reasons": "|".join(reasons),
        "frontier_status": "ineligible" if reasons else "unavailable_execution_mode",
        "frontier_objectives": "",
        "frontier_missing_common_costs": "",
        "frontier_comparable_methods": None,
        "non_dominated": None,
        **{
            f"{split}_{field}": value
            for split, summary in (("null", null), ("alternative", alternative))
            for field, value in summary.items()
            if field != "estimate"
        },
    }


def _dominates(left, right):
    return all(a <= b for a, b in zip(left, right)) and any(
        a < b for a, b in zip(left, right)
    )


def _mark_frontier(rows):
    modes = defaultdict(list)
    for row in rows:
        if row["eligible"] and row["execution_mode"] not in {
            "mismatched",
            "unknown",
            "unrecorded",
        }:
            modes[row["execution_mode"]].append(row)
    for members in modes.values():
        costs = [
            name
            for name in COST_COLUMNS
            if all(row[f"alternative_{name}"] is not None for row in members)
        ]
        missing = "|".join(
            f"alternative_{name}" for name in COST_COLUMNS if name not in costs
        )
        for row in members:
            row["frontier_missing_common_costs"] = missing
        if not any(name.endswith("wall_s") for name in costs):
            for row in members:
                row["frontier_status"] = "no_common_latency_measure"
            continue
        points = [
            (-row["power"], *(row[f"alternative_{name}"] for name in costs))
            for row in members
        ]
        objectives = "|".join(("power", *(f"alternative_{name}" for name in costs)))
        for row, point in zip(members, points):
            non_dominated = not any(_dominates(other, point) for other in points)
            row.update(
                frontier_status="non_dominated" if non_dominated else "dominated",
                frontier_objectives=objectives,
                frontier_comparable_methods=len(members),
                non_dominated=non_dominated,
            )


def summarize_frontier(rows, *, size_tolerance=0.10):
    """Return one row per deployable method and nominal case/alternative cell."""
    if not 0 < size_tolerance <= 1:
        raise ValueError("size tolerance must be in (0, 1]")
    null, alternatives = _index(rows)
    result = []
    for key, by_method in sorted(alternatives.items()):
        null_by_method = null[key[0]]
        if by_method.keys() != null_by_method.keys():
            raise ValueError(f"null and alternative methods disagree for {key!r}")
        group = [
            _frontier_row(key, method, null_by_method[method], summary, size_tolerance)
            for method, summary in sorted(by_method.items())
        ]
        _mark_frontier(group)
        result.extend(group)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metrics", type=Path, help="verified metrics.csv")
    parser.add_argument("output", type=Path, help="new frontier.csv")
    parser.add_argument("--size-tolerance", default=0.10, type=float)
    args = parser.parse_args()
    with args.metrics.open(newline="") as stream:
        rows = summarize_frontier(
            csv.DictReader(stream), size_tolerance=args.size_tolerance
        )
    write_table(args.output, rows)


if __name__ == "__main__":
    main()
