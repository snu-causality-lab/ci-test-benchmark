"""Compare calibrated power on jointly eligible conditions within fixed panels."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import fmean, median

from extension.build_method_profiles import panel as data_type, power_grade


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/common-panel-power.json"
EVIDENCE = "docs/ci-tests/evidence.csv"
PROFILES = "docs/ci-tests/profiles.json"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def as_rate(value):
    if not value:
        return None
    parsed = float(value)
    if not math.isfinite(parsed) or not 0 <= parsed <= 1:
        raise ValueError(f"Invalid rejection rate: {value}")
    return parsed


@dataclass(frozen=True)
class Condition:
    suite: str
    case: str
    n: int
    outcome: str
    strength: float | None
    population: str
    scheduled: tuple[str, ...]

    @property
    def key(self):
        return self.suite, self.case, self.n, self.outcome, self.strength

    def describe(self):
        return dict(suite=self.suite, case=self.case, n=self.n, alternative=self.outcome,
                    strength=self.strength, population=self.population)


@dataclass(frozen=True)
class Trial:
    attempted: int
    completed: int
    rate: float | None
    guide_difference: float | None = None


def read_trials(path):
    nulls, alts = {}, {}
    with path.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            if row["calibration"] != "calibrated":
                continue
            case = (row["suite"], row["case"], int(row["n"]))
            state = row["query_outcome"]
            if state == "null":
                table, key = nulls, (*case, row["method"])
            else:
                strength = float(row["strength"]) if row["strength"] else None
                table, key = alts, (*case, state, strength, row["method"])
            if key in table:
                raise ValueError(f"Duplicate calibrated row: {key}")
            rate = as_rate(row["rejection_rate"])
            attempted, completed = int(row["attempted"]), int(row["completed"])
            if not 0 <= completed <= attempted or (rate is not None and not completed):
                raise ValueError(f"Inconsistent completion counts: {key}")
            guide = row["power_minus_family_median"]
            table[key] = Trial(attempted, completed, rate, float(guide) if guide else None)
    return nulls, alts


def panel_design(spec, sources, family_groups):
    """Use the scheduled rosters to define the support before considering outcomes."""
    input_type = spec["input_type"]
    if spec["methods"] == "network_manifest":
        if spec["sources"] != ["External networks"]:
            raise ValueError("Network candidates require the external network source")
        methods = tuple(sources["External networks"]["panels"][input_type.lower()])
    else:
        methods = tuple(spec["methods"])
    if len(set(methods)) != len(methods) or len(methods) < 2:
        raise ValueError(f"Invalid candidate roster in {spec['id']}")

    conditions = []
    for suite in spec["sources"]:
        source = sources[suite]
        for case in source["cases"]:
            name = case["id"]
            if suite == "External networks":
                if case["panel"].title() != input_type:
                    continue
                for n in source["n"]:
                    conditions.append(Condition(suite, name, n, "fixed query bank", None, name,
                                                tuple(source["panels"][case["panel"]])))
            elif data_type(case["family"]) == input_type:
                family = family_groups.get(case["family"], case["family"])
                for outcome, strength in case["alternatives"]:
                    conditions.append(Condition(suite, name, case["n"], outcome, float(strength),
                                                family, tuple(case.get("methods", source["methods"]))))
    if not conditions or len(conditions) != len({c.key for c in conditions}):
        raise ValueError(f"Missing or duplicate conditions in {spec['id']}")
    return methods, conditions


def eligibility(null, alternative, size_band):
    reasons = []
    for label, trial in (("null", null), ("alt", alternative)):
        if trial is None:
            reasons.append(f"missing_{label}")
        elif trial.attempted < 1 or trial.completed != trial.attempted:
            reasons.append(f"incomplete_{label}")
        elif trial.rate is None:
            reasons.append(f"undefined_{label}_rate")
    if (null is not None and null.rate is not None
            and not size_band[0] <= null.rate <= size_band[1]):
        reasons.append("attained_size_outside_band")
    return reasons


def family_reference(powers, owners, *, min_families):
    by_family = defaultdict(list)
    for method, power in powers.items():
        by_family[owners[method]].append(power)
    if len(by_family) < min_families:
        return None
    return median(median(group) for group in by_family.values())


def pooled(values):
    """Average cells within each population before averaging populations."""
    return fmean(fmean(values_) for values_ in values.values()) if values else None


def analyze_panel(spec, methods, conditions, owners, trials, size_band):
    nulls, alts = trials
    support, details = [], []
    guide_differences, available_differences, common_differences = (
        defaultdict(list), defaultdict(list), defaultdict(list)
    )
    powers_by_population = {method: defaultdict(list) for method in methods}
    gaps_by_population = {method: defaultdict(list) for method in methods}
    joint, retained = [], []
    reference_family_count = len({owners[method] for method in methods})

    for condition in conditions:
        status = "unscheduled"
        absent = [method for method in methods if method not in condition.scheduled]
        base = dict(panel=spec["id"], input_type=spec["input_type"], **condition.describe())
        method_info = {}
        eligible = {}
        if not absent:
            joint.append(condition)
            for method in methods:
                null = nulls.get((condition.suite, condition.case, condition.n, method))
                alt = alts.get((*condition.key, method))
                reasons = eligibility(null, alt, size_band)
                method_info[method] = null, alt, reasons
                if alt is not None and alt.guide_difference is not None:
                    guide_differences[method].append(alt.guide_difference)
                if not reasons:
                    eligible[method] = alt.rate

            available_reference = family_reference(eligible, owners, min_families=3)
            if available_reference is not None:
                for method, power in eligible.items():
                    available_differences[method].append(power - available_reference)
            status = "excluded"
            if len(eligible) == len(methods):
                retained.append(condition)
                status = "retained"
                reference = family_reference(eligible, owners, min_families=1)
                for method, power in eligible.items():
                    powers_by_population[method][condition.population].append(power)
                    gaps_by_population[method][condition.population].append(power - reference)
                    if reference_family_count >= 3:
                        common_differences[method].append(power - reference)

        blocked = [m for m, (_, _, reasons) in method_info.items() if reasons]
        support.append(dict(**base, status=status, unscheduled_methods="|".join(absent),
                            ineligible_methods="|".join(blocked)))
        for method, (null, alt, reasons) in method_info.items():
            details.append(dict(
                **base, method=method, retained=status == "retained",
                eligible=not reasons, excluded_by="|".join(reasons),
                null_attempted=None if null is None else null.attempted,
                null_completed=None if null is None else null.completed,
                alt_attempted=None if alt is None else alt.attempted,
                alt_completed=None if alt is None else alt.completed,
                attained_type_i=None if null is None else null.rate,
                calibrated_power=None if alt is None else alt.rate,
            ))

    counts = dict(panel=spec["id"], input_type=spec["input_type"], candidates="|".join(methods),
                  method_family_count=reference_family_count, in_scope_conditions=len(conditions),
                  jointly_scheduled_conditions=len(joint), retained_conditions=len(retained),
                  jointly_scheduled_populations=len({c.population for c in joint}),
                  retained_populations=len({c.population for c in retained}))
    summaries = []
    for method in methods:
        guide = guide_differences[method]
        available = available_differences[method]
        common = common_differences[method]
        powers = powers_by_population[method]
        cells = [rate for rates in powers.values() for rate in rates]
        summaries.append(dict(
            panel=spec["id"], input_type=spec["input_type"], method=method,
            guide_rating_on_scheduled_conditions=power_grade(guide), guide_rating_conditions=len(guide),
            available_panel_rating=power_grade(available), available_panel_rating_conditions=len(available),
            common_panel_rating=power_grade(common), common_panel_rating_conditions=len(common),
            retained_conditions=len(retained), retained_populations=len(powers),
            mean_power_equal_population=pooled(powers),
            median_power_by_condition=median(cells) if cells else None,
            mean_power_difference_equal_population=pooled(gaps_by_population[method]),
            median_power_difference_by_condition=median(common) if common else None,
        ))
    return counts, support, details, summaries


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(destination, *, root=ROOT, manifest=MANIFEST):
    if destination.exists():
        raise FileExistsError(f"Use a new output directory: {destination}")
    plan = read_json(manifest)
    required = {EVIDENCE, PROFILES, *plan["sources"].values()}
    pins = plan["input_sha256"]
    if set(pins) != required:
        raise ValueError("Input pins must match the evidence, profiles and source manifests")
    for path, expected in pins.items():
        if digest(root / path) != expected:
            raise ValueError(f"Input digest mismatch: {path}")
    sources = {name: read_json(root / path) for name, path in plan["sources"].items()}
    owners = {method: family["slug"] for family in read_json(root / PROFILES)["families"]
              for method in family["ids"]}
    specs = plan["panels"]
    if len({spec["id"] for spec in specs}) != len(specs):
        raise ValueError("Panel IDs must be unique")
    size_band = plan["attained_type_i_band"]
    if not 0 <= size_band[0] <= size_band[1] <= 1:
        raise ValueError("Invalid attained size band")
    designs = [panel_design(spec, sources, plan["family_groups"]) for spec in specs]
    evidence = read_trials(root / EVIDENCE)
    coverage, conditions, cells, summaries = [], [], [], []
    for spec, (methods, design) in zip(specs, designs, strict=True):
        counts, support, detail, summary = analyze_panel(
            spec, methods, design, owners, evidence, size_band
        )
        coverage.append(counts)
        conditions.extend(support)
        cells.extend(detail)
        summaries.extend(summary)

    tables = {"coverage.csv": coverage, "conditions.csv": conditions,
              "method_cells.csv": cells, "power.csv": summaries}
    destination.mkdir(parents=True)
    for name, rows in tables.items():
        write_csv(destination / name, rows)
    receipt = {
        "manifest_sha256": digest(manifest),
        "inputs_sha256": pins,
        "code_sha256": digest(Path(__file__)),
        "rating_helper_sha256": digest(root / "extension/build_method_profiles.py"),
        "tables_sha256": {name: digest(destination / name) for name in tables},
        "panel_count": len(coverage),
        "attained_type_i_band": size_band,
        "population_weighting": "Equal weight across networks or generator groups and equal "
                                "weight across retained conditions within each group.",
        "rating_scope": "Ratings keep the existing unweighted condition-level thresholds. "
                        "The guide rating restricts the original scores to the jointly "
                        "scheduled conditions. The available-panel rating uses eligible "
                        "candidates from the fixed roster. The common-panel rating uses "
                        "only conditions where all candidates are eligible.",
    }
    (destination / "summary.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    run(args.destination, manifest=args.manifest)
