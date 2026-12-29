"""Exact sensitivity of historical power grades to the number of comparisons."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from math import comb, fsum, isfinite
from pathlib import Path
from statistics import median

from extension import build_method_profiles as guide


GRADES = ("Variable", "Weak", "Standard", "Strong")
EVIDENCE = "docs/ci-tests/evidence.csv"
RANKS = "docs/ci-tests/network-ranks.csv"
PROFILES = "docs/ci-tests/profiles.json"
CATALOG = "results/typed-mixed/catalog/implementations.csv"
BASELINE = "results/size-selection/grades.csv"


def _central_count(values, k, grade):
    """Count subsets by the sorted position(s) of their middle observation(s)."""
    n, side = len(values), (k - 1) // 2
    ways = 0
    for i in range(side, n - side):
        # For even k the middle pair must be consecutive within the chosen subset.
        right = [i] if k % 2 else range(i + 1, n - side)
        for j in right:
            if guide.power_grade([values[i], values[j]]) == grade:
                ways += comb(i, side) * comb(n - j - 1, side)
    return ways


def grade_counts(values, k):
    """Count equally likely k-subsets of distinct comparison IDs, retaining ties."""
    n = len(values)
    if not 2 <= k <= n or not all(isfinite(v) for v in values):
        raise ValueError("Need at least two finite comparisons and a feasible sample size")
    x = sorted(values)
    # Apply the same floating-point boundary rule as the published grades.
    labels = [guide.power_grade([v, v]) for v in x]
    no_loss = [v for v, g in zip(x, labels) if g != "Weak"]
    no_gain = [v for v, g in zip(x, labels) if g != "Strong"]
    total = comb(n, k)
    variable = total - comb(len(no_loss), k) - comb(len(no_gain), k) + comb(labels.count("Standard"), k)
    # A gain and a loss override any median grade. Exclude the opposite extreme first.
    strong = _central_count(no_loss, k, "Strong")
    weak = _central_count(no_gain, k, "Weak")
    return dict(Variable=variable, Weak=weak, Standard=total - variable - strong - weak, Strong=strong)


def inputs():
    plan = json.loads((guide.ROOT / "suites/rating-stability.json").read_bytes())
    pins = {f: plan["input_sha256"][f] for f in (EVIDENCE, RANKS, PROFILES, CATALOG)}
    receipt = json.loads((guide.ROOT / "results/size-selection/summary.json").read_bytes())
    pins[BASELINE] = receipt["tables"]["grades.csv"]
    for name, checksum in pins.items():
        if sha256((guide.ROOT / name).read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Changed grade input {name}")
    if tuple(plan["attained_size"]) != guide.SIZE_BAND or plan["power_margin"] != guide.POWER_MARGIN:
        raise ValueError("Grade thresholds changed")
    return pins


def differences():
    """Keep the same calibrated powers, replacing the network rows with inclusive ranks."""
    profiles = json.loads((guide.ROOT / PROFILES).read_bytes())
    owners = {m: group["slug"] for group in profiles["families"] for m in group["ids"]}
    oracles = {r["id"] for r in guide.read_csv(CATALOG) if r["oracle"] == "True"}
    rows = [r for r in guide.read_csv(EVIDENCE) if r["suite"] != "External networks"]
    rows.extend(guide.read_csv(RANKS))
    nulls, alternatives = {}, defaultdict(dict)
    for row in rows:
        m = row["method"]
        if (row["calibration"] != "calibrated" or m in oracles or not row["rejection_rate"]
                or row["completed"] != row["attempted"]):
            continue
        case = row["suite"], row["case"], row["n"]
        if row["query_outcome"] == "null":
            nulls[case, m] = float(row["rejection_rate"])
        else:
            alternatives[case, row["query_outcome"], row["strength"]][m] = row

    screened, expanded = defaultdict(dict), defaultdict(dict)
    for key, group in alternatives.items():
        complete = {m: row for m, row in group.items() if (key[0], m) in nulls}
        families = defaultdict(list)
        for m, row in complete.items():
            families[owners[m]].append(float(row["rejection_rate"]))
            # The published difference exists exactly when the screened panel qualified.
            if row["power_minus_family_median"]:
                screened[m][key] = float(row["power_minus_family_median"])
        if len(families) >= 3:
            center = median(median(v) for v in families.values())
            for m, row in complete.items():
                expanded[m][key] = float(row["rejection_rate"]) - center
    return screened, expanded


def analyze():
    pins = inputs()
    screened, expanded = differences()
    rows = []
    for r in guide.read_csv(BASELINE):
        if r["input_type"] != "All":
            continue
        method = r["method"]
        original, full = screened.pop(method, {}), expanded.pop(method, {})
        if not original.keys() <= full.keys():
            raise ValueError(f"Expanded schedule lost comparisons for {method}")
        for policy, scores in (("screened", original), ("complete", full)):
            if (r[policy] != guide.power_grade(list(scores.values()))
                    or int(r[policy + "_comparisons"]) != len(scores)):
                raise ValueError(f"Changed {policy} grade or count for {method}")
        k, n = len(original), len(full)
        if k < 2:
            continue
        fixed = guide.power_grade([full[key] for key in original])
        ways = grade_counts(list(full.values()), k)
        total = comb(n, k)
        rows.append(dict(method=method, screened=r["screened"], screened_comparisons=k,
                         fixed_conditions=fixed, complete=r["complete"], complete_comparisons=n,
                         subsets=total, p_switch=(total - ways[r["screened"]]) / total,
                         **{f"p_{g.lower()}": ways[g] / total for g in GRADES},
                         **{f"count_{g.lower()}": ways[g] for g in GRADES}))
    if screened or expanded or len(rows) != 29:
        raise ValueError("Unexpected historical grade coverage")
    changes = [r for r in rows if r["screened"] != r["complete"]]
    moves = [r for r in changes if r["complete"] == "Variable"]
    summary = dict(
        graded=len(rows), switches=len(changes), to_variable=len(moves),
        from_variable=sum(r["screened"] == "Variable" for r in changes),
        fixed_condition_switches=sum(r["fixed_conditions"] != r["screened"] for r in rows),
        fixed_condition_to_variable=sum(r["fixed_conditions"] == "Variable" and r["screened"] != "Variable"
                                        for r in rows),
        expected_switches=fsum(r["p_switch"] for r in rows),
        expected_to_variable=fsum(r["p_variable"] for r in rows if r["screened"] != "Variable"),
        expected_from_variable=fsum(r["p_switch"] for r in rows if r["screened"] == "Variable"),
        expected_same_new_grade_among_switches=fsum(r["p_" + r["complete"].lower()] for r in changes),
        expected_variable_among_moves=fsum(r["p_variable"] for r in moves),
        input_sha256=pins, source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    return rows, summary


def run(destination):
    rows, summary = analyze()
    destination.mkdir(parents=True, exist_ok=False)
    table = destination / "grades.csv"
    with table.open("x", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary["grades_sha256"] = sha256(table.read_bytes()).hexdigest()
    (destination / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(json.dumps(run(parser.parse_args().destination), indent=2))
