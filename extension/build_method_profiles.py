"""Regenerate the method comparison guide from published benchmark results."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/ci-tests"
STUDIES = (
    ("Holdout", "holdout-frozen", "results/holdout-frozen/summary/metrics.csv"),
    ("Extension", "extension-frozen", "results/extension-accuracy/accuracy/metrics.csv"),
    ("Categorical replay", "extension-frozen", "results/extension-categorical/accuracy/metrics.csv"),
    ("GFCM/FFCI", "gfcm-ffci-accuracy", "results/gfcm-ffci/accuracy/metrics.csv"),
    ("Typed", "typed-mixed-accuracy", "results/typed-mixed/accuracy/metrics.csv"),
)
NETWORKS = "results/networks"
NETWORK_RANKS = f"{NETWORKS}/rank-calibration/calibration.csv"
PANELS = ("Continuous", "Categorical", "Mixed")
SIZE_BAND = (.025, .075)
POWER_MARGIN = .10
MIN_COMPLETION = .95


def read_csv(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def number(value):
    return float(value) if value not in ("", "None", None) else None


def panel(family):
    if family == "categorical":
        return "Categorical"
    if family in ("linear_gaussian", "gaussian_copula", "tail_coupling"):
        return "Continuous"
    if family == "continuous_binary" or family.startswith(("mixed_", "mixcit_")):
        return "Mixed"
    raise ValueError(f"Unrecognized generator {family}")


@dataclass(frozen=True)
class Cell:
    source: str
    path: str
    panel: str
    case: str
    n: int
    method: str
    outcome: str
    strength: str
    mode: str
    attempted: int
    completed: int
    rate: float | None
    ci_low: float | None
    all_low: float | None

    @property
    def setting(self):
        return self.source, self.case, self.n

    @property
    def key(self):
        return (*self.setting, self.method, self.mode, self.outcome, self.strength)

    @property
    def eligible(self):
        return (self.attempted > 0 and self.completed / self.attempted >= MIN_COMPLETION
                and self.rate is not None)


def standalone_cells():
    for study, suite, path in STUDIES:
        spec = json.loads((ROOT / f"suites/{suite}.json").read_text(encoding="utf-8"))
        cases = {r["id"]: r for r in spec["cases"]}
        for row in read_csv(path):
            if float(row["alpha"]) != .05:
                continue
            if study == "Extension" and row["case"].startswith("extension-discrete-"):
                continue  # The categorical replay replaces these rows on the same draws.
            case = cases[row["case"]]
            yield Cell(study, path, panel(case["family"]), row["case"], case["n"], row["method"],
                       row["alternative"], row["strength"],
                       {"nominal": "native", "matched": "calibrated"}[row["calibration"]],
                       int(row["attempted"]), int(row["completed"]), number(row["rejection_rate"]),
                       number(row["conditional_mc95_low"]), number(row["all_attempts_low"]))


def network_cells():
    native = f"{NETWORKS}/methods.csv"
    calibrated = f"{NETWORKS}/calibration.csv"
    for row in read_csv(native):
        meta = ("External networks", native, row["panel"].title(), row["case"],
                int(row["n"]), row["method"])
        for kind, outcome, key in (("null", "null", "type_i"), ("alt", "fixed query bank", "power")):
            yield Cell(*meta, outcome, "", "native", int(row[f"{kind}_queries"]), int(row[f"{kind}_ok"]),
                       number(row[f"{key}_success"]), number(row[f"{key}_success_lo"]),
                       number(row[f"{key}_missing_low"]))
    yield from calibrated_network_cells(calibrated)


def calibrated_network_cells(calibrated, policy=None):
    for row in read_csv(calibrated):
        if row["split"] != "cross_fitted" or row.get("policy") != policy:
            continue
        meta = ("External networks", calibrated, row["panel"].title(), row["case"],
                int(row["n"]), row["method"])
        for kind, outcome in (("type_i", "null"), ("power", "fixed query bank")):
            yield Cell(*meta, outcome, "", "calibrated",
                       int(row[f"{kind}_scheduled"]), int(row[f"{kind}_valid"]),
                       number(row[f"calibrated_{kind}_valid_rate"]), None,
                       number(row[f"calibrated_{kind}_missing_low"]))


def native_grade(rows):
    if not rows:
        return "—"
    if any(r.all_low is not None and r.all_low >= .10
           and r.ci_low is not None and r.ci_low > .05 for r in rows):
        return "×"
    return "○" if all(SIZE_BAND[0] <= r.rate <= SIZE_BAND[1] for r in rows) else "△"


def reference_differences(cells, owners, oracles):
    nulls = {(*r.setting, r.method): r for r in cells if r.mode == "calibrated" and r.outcome == "null"}
    comparisons = defaultdict(list)
    for r in cells:
        if (r.mode != "calibrated" or r.outcome == "null" or not r.eligible
                or r.completed != r.attempted or r.method in oracles):
            continue
        null = nulls.get((*r.setting, r.method))
        if (null and null.eligible and null.completed == null.attempted
                and SIZE_BAND[0] <= null.rate <= SIZE_BAND[1]):
            comparisons[(*r.setting, r.outcome, r.strength)].append(r)
    deltas = {}
    for rows in comparisons.values():
        families = defaultdict(list)
        for r in rows:
            families[owners[r.method]].append(r.rate)
        if len(families) >= 3:
            reference = median(median(rates) for rates in families.values())
            deltas.update({r.key: r.rate - reference for r in rows})
    return deltas


def power_grade(deltas):
    if len(deltas) < 2:
        return "—"
    cutoff = POWER_MARGIN - 1e-12
    if min(deltas) <= -cutoff and max(deltas) >= cutoff:
        return "Variable"
    center = median(deltas)
    if center >= cutoff:
        return "Strong"
    if center <= -cutoff:
        return "Weak"
    return "Standard"


def scope(rows, deltas):
    nulls = [r for r in rows if r.outcome == "null" and r.mode == "native" and r.eligible]
    ranked = [r for r in rows if r.key in deltas]
    size = f"{native_grade(nulls)} [{len(nulls)}]" if nulls else "—"
    power = f"{power_grade([deltas[r.key] for r in ranked])} [{len(ranked)}]" if ranked else "—"
    return size, power, nulls, ranked


def md_table(headers, rows):
    def line(cells):
        return "| " + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in cells) + " |"
    return "\n".join(line(r) for r in (headers, ["---"] * len(headers), *rows))


def link(label, path):
    return f"[{label}](../../{path})"


def anchor(method):
    return method.replace("_", "-")


def rate_range(rates, digits=1):
    if not rates:
        return "—"
    low, high = f"{100 * min(rates):.{digits}f}", f"{100 * max(rates):.{digits}f}"
    return f"{low}%" if low == high else f"{low}–{high}%"


def graph_null_rates():
    rates = defaultdict(list)
    for row in read_csv("results/discovery/recovery.csv"):
        if row["type_i"] and int(row["fixed_ok"]) == int(row["scheduled"]):
            rates[row["method"]].append(float(row["type_i"]))
    return rates


def resource_tables():
    resources = defaultdict(list)
    sources = (
        ("Typed fresh-worker trials", "results/typed-mixed/cost/metrics.csv"),
        ("Extension fresh-worker trials", "results/extension-cost/cost/metrics.csv"),
        ("Corrected categorical fresh-worker trials", "results/extension-categorical/cost/metrics.csv"),
        ("GFCM/FFCI fresh-worker trials", "results/gfcm-ffci/cost/metrics.csv"),
        ("External warm query and search phases", f"{NETWORKS}/methods.csv"),
    )
    for label, path in sources:
        for method in sorted({row["method"] for row in read_csv(path)
                              if not ("extension-cost/" in path and row["case"] == "extension-cold-discrete")}):
            resources[method].append(link(label, path))
    return resources


def validate(profiles, catalog):
    owners = {}
    slugs = set()
    for profile in profiles:
        slug = profile["slug"]
        if not slug.replace("-", "").isalnum() or slug in slugs or slug == "readme":
            raise ValueError(f"Invalid or duplicate profile {slug}")
        slugs.add(slug)
        if not profile["ids"] or not profile["evidence"]:
            raise ValueError(f"Missing configurations or evidence for {slug}")
        for method in profile["ids"]:
            if method not in catalog or method in owners:
                raise ValueError(f"Invalid or duplicate configuration: {method}")
            owners[method] = slug
        for item in profile["evidence"]:
            if not (ROOT / item["path"].split("#")[0]).is_file():
                raise ValueError(f"Missing evidence for {slug}: {item['path']}")
    if owners.keys() != catalog.keys():
        raise ValueError(f"Missing configurations: {sorted(catalog.keys() - owners.keys())}")
    return owners


INTRO = """# CI test comparison guide

[Tuning coverage](../../results/sensitivity/coverage.md) · [Continuous](#continuous-inputs) · [Paired linear nulls](#linear-nulls-under-both-signs) · [Categorical](#categorical-inputs) · [Mixed](#mixed-covariates) · [All configurations](#compare-configurations) · [Historical power grades](#historical-power-grades)

These tables show how rejection rates depend on the data generator and the choice of implementation. Open a method name for assumptions, tuning, power and costs. A rate close to 5% in one row gives little evidence about adjustment in a different design.

[Choose by the types of X, Y, and Z](../methods.md#choose-a-ci-test) · [Calibrated power on common conditions](../../results/common-panel-power/README.md) · [Runtime and memory](../../results/README.md#time-and-memory) · [Discovery results](../../results/README.md#causal-discovery)

## Native Type I error on shared data

The CI tests target **5%**. In the original panels, the tests in each row used the same {draws} null datasets and their own p-values. All reported calls completed. **n** counts observations and **d** counts conditioning variables. Differences of a few percentage points can reflect sampling variation. A [separate comparison](#linear-nulls-under-both-signs) used 2,000 pairs per dimension.

Each table also gives the highest observed rate on [fixed queries from fitted networks](../../results/networks/README.md) across three networks and five sample sizes. These rates include marginal queries where available. [Queries that require adjustment in the graph](../../results/networks/adjustment/README.md) form a smaller subset.

**Follow-ups on the same draws.** The original panels were fixed before evaluation. We added empirical KCI and the [Fisher Z control ignoring Z](../../results/challenge-v2/README.md#what-happens-if-we-ignore-z) after inspecting the results. For mixed data we used [rank permutation and exact tests](../../results/mixed-marginal/README.md). Controls test marginal association. They can reject when conditional independence holds. A dash marks an untested case.

[Original design](../evaluation-plan-v2.md#new-standalone-comparisons) · [Original pointwise 95% intervals](../../results/challenge-v2/rates.csv) · [Original paired differences](../../results/challenge-v2/paired.csv) · [Power and coverage](../../results/challenge-v2/README.md)

{shared}

**Scope of the power comparisons.** All three shared alternatives use nonnegative latent innovation correlations. Avoid choosing a test from those power estimates alone when the direction is unknown. A [paired follow-up](../../results/direction/README.md) reversed the correlation while holding the common causes fixed. With two covariates in the curved model, empirical KCI trailed Fisher Z by 22.9 percentage points after calibration in the positive direction and led by 40.4 points in the negative direction. Their native null rejection rates were 5.8% and 44.2%. Among the four tests with observed native size at or below 7.5% there, [kernel ridge GCM](../../results/direction/pairs/README.md) had the highest observed power in both directions. A different question is whether the association changes sign *within* a dataset. See the [separate sign-changing and tail alternatives](../../results/extension-accuracy/accuracy/README.md).

**Using CI tests in PC-Stable.** On HEALTHCARE, choosing a test by fixed-query balanced accuracy cost 8.54 and 10.73 adjacency F1 points relative to GFCM in the two splits when training on other networks. Training on the target still cost 9.10 and 11.90 points. Across the other eight targets, the intervals with reselection included zero under either rule. Changing [which 16 queries entered selection](../../results/networks/healthcare-bank/subsets/README.md) often recovered much of the loss on this target. [Both training sources and all target omissions](../../results/networks/local/README.md) · [Collider decisions](../../results/collider-rules/README.md)

## Compare configurations

Each range shows native null rejection at 5% **within one study and one configuration**. Brackets count settings. A dash means no eligible result in the studies shown. Designs and sample sizes differ across studies. Compare tests on shared settings before interpreting a range.

- **Shared simulations.** Continuous, categorical and mixed panels used 240 datasets per setting. Paired linear nulls used 2,000 per sign and dimension. The [additional linear settings](../../results/paired-grid/README.md) cover d = 20, 50 and 100 only. The [binary signs](../../results/binary-sign/README.md) use 2,000 per sign at d = 6.
- **Four designs** shows the same setting on [four evaluation mechanisms](../../results/sensitivity/coverage.md) with n = 160 and 160 datasets each. **Shared parent** uses [1,000 nulls per setting](../../results/shared-parent/README.md) at n = 256, two frequencies and d = 2 or 3. GP KCI covers only ω = 1.6 and d = 3 there.
- **Graph queries.** Network includes all available orders, including order 0 (empty Z). The range for orders 1–2 excludes marginal queries. **Connected** restricts those orders to pairs that are d-connected before conditioning and d-separated given Z. Designed graphs use a separate query bank.

For Connected, [10/15 cells] means that 10 of the 15 network and sample size combinations had at least one such question and at least 95% completion. **0.0% means zero observed rejections.** A cell with no such questions contributes no rate. The continuous panel has just two distinct connected questions across five sample sizes. Marginal association can be weak even for d-connected pairs. Check the [control ignoring Z and the paired differences](../../results/networks/adjustment/README.md) before interpreting low rejection as successful adjustment.

Other simulations and fitted networks also require at least 95% completion per setting, checked separately for each query subset. The original ratings exclude the shared studies and GP sensitivity results.

[Other simulations and network queries](evidence.csv) · [By conditioning order](../../results/networks/strata.csv) · [Designed graph queries](../../results/discovery/recovery.csv) · [Power on common conditions](../../results/common-panel-power/README.md)

"""

HISTORICAL = """## Historical power grades

Only [two of 29 grades](../../results/rating-stability/README.md) met the repeat and design count thresholds and survived every single-design omission. Use these grades to examine the sensitivity of the earlier standalone and network results. The shared panels above and the [larger graph study](../../results/large-graphs/README.md) are separate evaluations.

**Removing the size screen changes {changed} of {graded} overall power grades**, including {weak}. [CMIknnMixed](cmiknnmixed.md) gains enough comparisons for a first grade. Calibrating power in this benchmark requires simulated reference nulls. [Rating rules](#how-to-read-the-ratings)

{screen}

{stability}

"""

RUBRIC = """## How to read the ratings

**Historical native size at 5%.** Method pages retain the original symbols for the earlier standalone and external network studies. ○ means every eligible null estimate was between 2.5% and 7.5%. × flags at least one setting where rejection was at least 10% even if every failed call is counted as a nonrejection, with a pointwise 95% lower interval above 5% among valid answers. △ covers other patterns, including conservative rates. An eligible row has at least 95% completion. A symbol can summarize a single setting. The designed-graph range comes from [fully completed fixed-query trials in the PC-Stable and FCI study](../../results/discovery/recovery.csv).

**Power after calibration.** We compare the same alternative at the same strength, sample size, and query workload within each run. Both rules require complete null and alternative results and at least three eligible method families. The original screen also requires an attained calibrated Type I error from 2.5% to 7.5%. We recompute the reference under each rule as the median of the eligible family medians. Strong and Weak mean the median power difference is at least +10 or at most −10 percentage points. Standard covers the middle. Variable takes precedence when both a gain and a loss reach 10 points across the comparisons. Unrated means fewer than two comparisons. Oracle tests are excluded from the rankings. Relative power can be high when absolute power is low.

**Ties and coverage.** A reference p-value tied with the test p-value counts against rejection. When many values tie at the minimum, the smallest attainable rank can exceed 5%. External networks use pooled reference queries from other draws of the same fitted network. These queries can share observations. The [comparison by calibration rule](power-by-rule.csv) shows grades and comparison counts under inclusive ranks and the original fractional boundary on networks.

Each configuration can receive its rating from a different set of alternatives. For comparisons on the same eligible conditions, see the [network panels under both rules](../../results/networks/rank-calibration/README.md) and [standalone panels](../../results/common-panel-power/README.md).

**Working assumptions and settings.** Read the working-model column for assumptions such as joint Gaussianity, a regression model, or a known conditional law. A Gaussian kernel specifies similarity between observations. The settings column shows choices the benchmark fixes or estimates automatically.

**Sensitivity.** See [which settings we varied](../../results/sensitivity/coverage.md). The labels summarize the evidence for each method. Sensitive or Varies by scenario indicates observed changes across settings. Limited comparison means the guide has a narrow setting or implementation contrast. Unmeasured indicates a lack of controlled tuning evidence in this guide. No tuning refers to the measured configuration.

The rating sources are the [frozen holdout](../../results/holdout-frozen/summary/README.md), [extension](../../results/extension-accuracy/accuracy/README.md), [corrected categorical replay](../../results/extension-categorical/accuracy/README.md), [GFCM/FFCI comparison](../../results/gfcm-ffci/accuracy/README.md), [typed scenarios](../../results/typed-mixed/accuracy/README.md), and [fixed queries from external networks](../../results/networks/README.md). The categorical replay replaces the corresponding extension rows. Matched-null and cross-fitted calibration use simulated reference nulls. Some settings share a generator or samples. The guide uses descriptive thresholds. The result pages provide uncertainty, design details, and additional studies.

[Standalone and original network evidence](evidence.csv) · [Network evidence using inclusive ranks](network-ranks.csv) · [Configuration catalog](../../results/typed-mixed/catalog/README.md) · [Rebuild this guide](../../extension/build_method_profiles.py)
"""


def stability_rows(ratings, deletions):
    """Keep only omissions that remove at least one observed power comparison."""
    rows = {(r["method"], r["input_type"]): dict(r, omissions={}) for r in ratings}
    if len(rows) != len(ratings):
        raise ValueError("Duplicate stability row")
    removed = defaultdict(int)
    seen = set()
    for deletion in deletions:
        key = deletion["method"], deletion["input_type"]
        design = deletion["omitted_design"]
        if key not in rows or (key, design) in seen:
            raise ValueError(f"Unmatched or duplicate omission for {key}, {design}")
        seen.add((key, design))
        row = rows[key]
        kept = int(deletion["power_comparisons"])
        grade = deletion["power_grade"]
        lost = int(row["power_comparisons"]) - kept
        if kept < 0 or lost < 0 or (kept < 2) != (grade == "—") or (not lost and grade != row["observed_power_grade"]):
            raise ValueError(f"Inconsistent power omission for {key}, {design}")
        if lost:
            row["omissions"][design] = grade
            removed[key] += lost
    for key, row in rows.items():
        if removed[key] != int(row["power_comparisons"]) or len(row["omissions"]) != int(row["power_designs"]):
            raise ValueError(f"Incomplete power omissions for {key}")
    return rows


def screening_rows(ratings, comparisons):
    """Join the sensitivity results only if they reproduce the historical screen."""
    joined = {}
    for row in comparisons:
        key = row["method"], row["input_type"]
        if key not in ratings or key in joined:
            raise ValueError(f"Unmatched or duplicate size comparison for {key}")
        original = ratings[key]
        count, complete = int(row["screened_comparisons"]), int(row["complete_comparisons"])
        if (row["screened"] != original["observed_power_grade"] or count != int(original["power_comparisons"])
                or complete < count or (complete < 2) != (row["complete"] == "—")
                or row["complete"] not in {"—", "Standard", "Weak", "Strong", "Variable"}):
            raise ValueError(f"Inconsistent power comparison for {key}")
        joined[key] = dict(original, complete=row["complete"], complete_comparisons=complete)
    if joined.keys() != ratings.keys():
        raise ValueError("Incomplete size comparisons")
    return joined


def omission_label(row):
    grades = list(row["omissions"].values())
    if row["observed_power_grade"] == "—":
        return ""
    n = len(grades)
    lost = grades.count("—")
    changed = n - grades.count(row["observed_power_grade"]) - lost
    labels = []
    if changed:
        labels.append(f"{changed}/{n} changed")
    if lost:
        labels.append(f"{lost}/{n} unrated")
    return "<br>".join(labels) or f"{n}/{n} same"


def omission_notes(rows):
    changes = defaultdict(list)
    for row in rows:
        original = row["observed_power_grade"]
        if original == "—":
            continue
        scope = "overall" if row["input_type"] == "All" else row["input_type"].lower()
        by_grade = defaultdict(list)
        for design, grade in row["omissions"].items():
            if grade != original:
                by_grade[grade].append(f"`{design}`")
        for grade, designs in by_grade.items():
            changes[original, grade, " or ".join(designs)].append(scope)
    notes = []
    for (original, grade, designs), scopes in changes.items():
        target = " and ".join(scopes) + (" grade" if len(scopes) == 1 else " grades")
        if grade == "—":
            notes.append(f"Omitting {designs} leaves too few comparisons to assign the {target}.")
        else:
            notes.append(f"Omitting {designs} changes the {target} from {original} to {grade}.")
    return " ".join(notes)


def annotate(size, power, row):
    """Display agreement without changing any of the frozen descriptive grades."""
    def repeated(metric):
        return int(row[f"{metric}_designs"]) >= 2 and float(row[f"{metric}_same_grade"]) >= .80

    def label(value, metric):
        grade = row[f"observed_{metric}_grade"]
        if value.split()[0] != grade:
            raise ValueError(f"Ratings and stability inputs disagree for {row['method']}")
        if grade == "—":
            return value
        agreement = float(row[f"{metric}_same_grade"])
        flag = "" if repeated(metric) else " †"
        return f"{value}{flag}<br>{agreement:.2%} repeat"
    result = f"With screen · {label(power, 'power')}"
    grade = row["observed_power_grade"]
    complete = row["complete"]
    if grade != "—":
        retained = repeated("power") and set(row["omissions"].values()) == {grade}
        status = "Passed both checks" if retained else "Unstable grade"
        result = f"**{status}** · {result}<br>{omission_label(row)}"
    else:
        result = f"With screen · Unrated [{row['power_comparisons']}]"
    alternative = f"No screen · {complete if complete != '—' else 'Unrated'} [{row['complete_comparisons']}]"
    if grade != "—" and grade != complete:
        alternative = f"**{alternative}**"
    if complete != "—":
        alternative += " · Stability untested"
    return label(size, "native"), f"{result}<br>{alternative}"


SCREEN = ("**Calibrated power.** *With screen* requires an observed Type I error after calibration of "
          "2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible "
          "comparisons. Removing the screen can add alternatives. The reference median can change even "
          "if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. "
          "[How the screen affects coverage](../../results/size-selection/README.md) · "
          "[Grades and counts](../../results/size-selection/grades.csv)")


STABILITY = ("**Unstable grade** means the screened power grade failed at least one of two descriptive checks. "
             "A passing grade draws on at least two designs, repeats in at least 80% of resamples and "
             "survives every single-design omission. "
             "Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. "
             "We checked stability only for grades with the size screen.\n\n"
             "**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. "
             "**†** flags a rating based on one design or repeated in fewer than 80% of samples. "
             "A high percentage describes stability within the sampled designs.\n\n"
             "**Screened power grades after omitting one design.** We remove each contributing generator group or fitted "
             "network in turn. Fractions count omissions that changed the grade or left too few comparisons "
             "(unrated). *Same* means every omission preserved the grade. "
             "[Results by design](../../results/rating-stability/omit-design.csv) · "
             "[How to interpret the counts](../../results/rating-stability/README.md)")


def published_table(study, name="rates.csv"):
    folder = ROOT / "results" / study
    receipt = json.loads((folder / "summary.json").read_bytes())
    path = folder / name
    if sha256(path.read_bytes()).hexdigest() != receipt["tables"][name]:
        raise ValueError(f"Changed published table {study}/{name}")
    return read_csv(path)


# Match the measured configuration, including port, feature count, width and penalty.
GRID_IDS = {
    ("kci", "empirical"): "kci_causal_learn",
    ("kci", "median"): "kci_causal_learn_median",
    ("rcit", "100"): "rcit_causal_learn",
    ("rcot", "100"): "rcot_causal_learn",
    ("rcot", "25"): "rcot_causal_learn_rff25",
    ("gcm_krr", "0.001"): "gcm_krr",
    ("gcm_krr", "0.0001"): "gcm_krr_low_ridge",
    ("crt_local_kde", "0.5"): "crt_local_kde",
}


def fixed_null_ranges(rows, ids, cases, total, *, attempted="scheduled", rejected="rejections"):
    """Accept one complete native evaluation per specified setting and design."""
    expected = {(key, case) for key in ids for case in cases}
    counts = defaultdict(list)
    for key, case, row in rows:
        if key not in ids:
            continue
        count = int(row[rejected])
        if ((key, case) not in expected or not 0 <= count <= total
                or not int(row[attempted]) == int(row["completed"]) == total
                or float(row["rate"]) != count / total):
            raise ValueError(f"Invalid fixed null rate for {key}, {case}")
        expected.remove((key, case))
        counts[ids[key]].append(count)
    if expected or len(counts) != len(ids):
        raise ValueError("Incomplete or ambiguous fixed null panel")

    def percent(count):
        return str((Decimal(count * 100) / total).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))

    return {method: ("–".join(dict.fromkeys(map(percent, (min(ns), max(ns))))) + "%", len(ns))
            for method, ns in counts.items()}


def additional_nulls():
    """Keep each follow-up separate from the historical grades and from other panels."""
    panels = defaultdict(list)

    def add(study, name, spans):
        for method, (span, count) in spans.items():
            panels[method].append(f"[{name} {span}](../../results/{study}/README.md) [{count}]")

    # The five-dimension paired panel already covers empirical KCI, RCoT 100 and GCM .001.
    linear = {"cl_median": "kci_causal_learn_median", "rcot_25": "rcot_causal_learn_rff25",
              "gcm_krr_0.0001": "gcm_krr_low_ridge"}
    signs = ("cancellation", "reinforcement")
    rows = ((r["method"], (int(r["dz"]), r["design"]), r) for r in published_table("paired-grid")
            if r["split"] == "null")
    add("paired-grid", "Linear d ≥ 20", fixed_null_ranges(
        rows, linear, [(d, sign) for d in (20, 50, 100) for sign in signs], 2000))
    binary = ("g2_stratified_asymptotic", "g2_stratified_perm", "dg_lrt_tetrad", "gfcm_author")
    rows = ((r["method"], r["design"], r) for r in published_table("binary-sign"))
    add("binary-sign", "Binary signs", fixed_null_ranges(rows, {m: m for m in binary}, signs, 2000))

    rows = (((r["method"], r["setting"]), r["case"], r) for r in published_table("budget-scale")
            if (r["stage"], r["split"], r["mode"]) == ("evaluation", "null", "native"))
    cases = ("heteroskedastic", "nonlinear_holdout", "gaussian_copula", "tail_coupling")
    add("budget-scale", "Four designs", fixed_null_ranges(
        rows, GRID_IDS, cases, 160, attempted="attempted", rejected="rejected"))

    rows = (((r["method"], r["setting"]), (float(r["omega"]), int(r["dz"])), r)
            for r in published_table("shared-parent") if r["rule"] == "native" and r["split"] == "null")
    add("shared-parent", "Shared parent", fixed_null_ranges(
        rows, GRID_IDS | {("fisher_z", "ols"): "fisher_z"}, [(w, d) for w in (.4, 1.6) for d in (2, 3)], 1000))
    rows = (((r["method"], r["setting"]), r["split"], r) for r in published_table("shared-parent/gp")
            if r["rule"] == "native" and r["split"] == "null")
    add("shared-parent/gp", "Shared parent", fixed_null_ranges(
        rows, {("kci", "gp"): "kci_causal_learn_gp"}, ["null"], 1000))
    return panels


def nonempty_network_counts(methods, strata):
    """Reconcile order counts against each network, sample size and implementation."""
    def counts(row):
        values = tuple(int(row[k]) for k in ("null_queries", "null_ok", "null_rejections"))
        if not 0 <= values[2] <= values[1] <= values[0]:
            raise ValueError("Invalid network counts")
        return values

    def key(row):
        return row["case"], row["n"], row["method"]

    totals = {key(r): counts(r) for r in methods}
    grouped = defaultdict(dict)
    for row in strata:
        if row["stratum"] != "order":
            continue
        k, order = key(row), int(row["value"])
        if order not in (0, 1, 2) or order in grouped[k]:
            raise ValueError(f"Unexpected network order {order} for {k}")
        grouped[k][order] = counts(row)
    if len(totals) != len(methods) or totals.keys() != grouped.keys():
        raise ValueError("Network settings differ by source")
    result = {}
    for k, orders in grouped.items():
        if tuple(map(sum, zip(*orders.values()))) != totals[k]:
            raise ValueError(f"Network order totals differ for {k}")
        result[k] = tuple(a - b for a, b in zip(totals[k], orders.get(0, (0, 0, 0))))
    return result


def coverage_range(label, rates, total):
    count = str(total) if len(rates) == total else f"{len(rates)}/{total} eligible"
    return f"{label} {rate_range(rates)} [{count}]"


def connected_ranges(nonempty, rows, ranges):
    """Count supported network × n cells separately from the 95% completion screen."""
    support = defaultdict(list)
    remaining = set(nonempty)
    for row in rows:
        if row["stratum"] != "connected":
            continue
        k = row["case"], row["n"], row["method"]
        scheduled, valid, rejected = (int(row[c]) for c in ("scheduled", "valid", "rejected"))
        rate = number(row["rate"])
        if (k not in remaining or not 0 <= rejected <= valid <= scheduled
                or scheduled != 48 * int(row["questions"])
                or rate != (rejected / valid if valid else None)):
            raise ValueError(f"Invalid connected network cell {k}")
        remaining.remove(k)
        residual = [a - b for a, b in zip(nonempty[k], (scheduled, valid, rejected))]
        if not 0 <= residual[2] <= residual[1] <= residual[0]:
            raise ValueError(f"Connected queries exceed the nonempty bank for {k}")
        support[k[-1]].append((scheduled, valid, rate))
    if remaining:
        raise ValueError("Incomplete connected network panel")
    result = {}
    for row in ranges:
        if (row["panel"], row["stratum"]) != ("all", "connected"):
            continue
        m = row["method"]
        cells = support.pop(m, [])
        observed = [r for _, _, r in cells if r is not None]
        eligible = [r for n, valid, r in cells if n and valid / n >= MIN_COMPLETION]
        supported = sum(n > 0 for n, _, _ in cells)
        if (not cells or int(row["cells"]) != len(cells) or int(row["observed"]) != len(observed)
                or number(row["rate_min"]) != min(observed, default=None)
                or number(row["rate_max"]) != max(observed, default=None)):
            raise ValueError(f"Inconsistent connected network range for {m}")
        lost = supported - len(eligible)
        exclusions = f", {lost} below 95%" if lost else ""
        result[m] = f"Connected {rate_range(eligible)} [{len(eligible)}/{len(cells)} cells{exclusions}]"
    if support:
        raise ValueError("Missing connected network ranges")
    return result


def network_ranges():
    counts = nonempty_network_counts(published_table("networks", "methods.csv"),
                                     published_table("networks", "strata.csv"))
    connected = connected_ranges(counts, published_table("networks/adjustment"),
                                 published_table("networks/adjustment", "ranges.csv"))
    per_method = defaultdict(list)
    for (_, _, m), (scheduled, completed, rejected) in counts.items():
        if scheduled:
            per_method[m].append(rejected / completed if completed >= MIN_COMPLETION * scheduled else None)
    return {m: coverage_range("Orders 1–2", [v for v in rates if v is not None], len(rates))
            + "<br>" + connected[m]
            for m, rates in per_method.items()}


def native_sources(records):
    sources = defaultdict(list)
    for r in records:
        if r.mode == "native" and r.outcome == "null":
            label = "Network" if r.source == "External networks" else "Standalone"
            sources[label].append(r)
    spans = []
    for label, rows in sources.items():
        rates = [r.rate for r in rows if r.eligible]
        spans.append(coverage_range(label, rates, len(rows)))
    return "<br>".join(spans) or "—"


def index(profiles, catalog, by_method, diffs, graph_rates, stability, plan, shared, fresh, paired, additional):
    rows = []
    grades = []
    conditional = network_ranges()
    if not (conditional.keys() | additional.keys()) <= catalog.keys():
        raise ValueError("Unregistered configuration in a follow-up")
    for profile in profiles:
        for method in profile["ids"]:
            records = by_method[method]
            measured = ", ".join(kind for kind in PANELS if any(r.panel == kind for r in records)) or "—"
            title = f"[{catalog[method]['label']}]({profile['slug']}.md#{anchor(method)})"
            size, power, nulls, _ = scope(records, diffs)
            _, power = annotate(size, power, stability[method, "All"])
            grades.append((title, power))
            sensitivity = profile.get("configuration_sensitivity", {}).get(method, profile["sensitivity"])
            if method == "kci_rbf_median":
                sensitivity = link("Sensitive in 40-setting study", "results/kci-dimension/README.md")
            settings = profile.get("configuration_settings", {}).get(method, profile["settings"])
            tuning = sensitivity if method in ("fisher_z", "gcm_linear") else f"{settings}<br>{sensitivity}"
            matched = "<br>".join(f"[{kind.title()} {rates}](#{slug}) [{count}]"
                                  for kind, slug, rates, count in fresh[method])
            if method == "kci_causal_learn":
                matched = f"Post hoc<br>{matched}"
            if method in paired:
                span = rate_range(paired[method].values(), 2)
                matched += f"<br>[Paired {span}](#linear-nulls-under-both-signs) [{len(paired[method])}]"
            graph = graph_rates[method]
            earlier = native_sources(r for r in records if r.source != "External networks")
            network = native_sources(r for r in records if r.source == "External networks")
            queries = []
            if network != "—":
                queries.extend([network + " (all orders)", conditional[method]])
            if graph:
                queries.append(f"Designed {rate_range(graph)} [{len(graph)}]")
            structure = profile["structure"]
            if method == "kci_causal_learn_gp":
                measured = "Continuous (sensitivity study)"
                matched = "[GP, d = 3, 5.20% / 4.75%](../../results/gp-sign/README.md)"
                earlier = ("[Sensitivity 3.25–6.75%](../../results/sensitivity/rates.csv) [7]<br>"
                           "[Pilot d = 20, 36/58 and d = 50, 60/60](../../results/kci-dimension/gp.csv)")
                structure = "Fits two Gaussian processes for the conditioning kernels and penalties."
            elif method == "crt_local_binary":
                measured = "Mixed (endpoint-order study)"
                earlier = "[Binary X, 4.7%](../../results/endpoint-order/summary.csv) [1]<br>Outside the grades"
            matched = "<br>".join(filter(None, [matched, *additional.get(method, ())]))
            rows.append((f"{title}<br>{measured}", matched or "—", earlier,
                         "<br>".join(queries) or "—", tuning, structure))
    graded = [r for (_, kind), r in stability.items() if kind == "All" and r["observed_power_grade"] != "—"]
    changed = [r for r in graded if r["observed_power_grade"] != r["complete"]]
    weak = sum(r["observed_power_grade"] == "Weak" for r in graded)
    moved = sum(r["observed_power_grade"] == "Weak" for r in changed)
    weak_count = f"all {weak}" if moved == weak else f"{moved} of {weak}"
    intro = INTRO.format(shared=shared, draws=plan["evaluation"])
    evidence = md_table(("Configuration and earlier inputs", "Shared simulations", "Other simulations",
                         "Graph queries", "Settings and sensitivity", "Working model or statistic"), rows)
    history = HISTORICAL.format(stability=STABILITY, screen=SCREEN, graded=len(graded),
                                changed=len(changed), weak=f"{weak_count} Weak grades")
    return "\n\n".join((intro + evidence, history + md_table(("Configuration", "Historical power grades"), grades), RUBRIC))


DESIGNS = {
    "linear": ("continuous", "Linear"),
    "curved": ("continuous", "Curved"),
    "small_noise": ("continuous", "Curved, small noise"),
    "student": ("continuous", "Curved, Student t(3)"),
    "binary": ("categorical", "Binary"),
    "penguins_cc": ("mixed", "Continuous / continuous"),
    "penguins_cn": ("mixed", "Continuous / binary"),
    "penguins_nn": ("mixed", "Binary / binary"),
}
SHORT_NAMES = {
    "fisher_z": "Fisher Z", "gcm_linear": "OLS GCM", "gcm_krr": "Kernel ridge GCM",
    "rcot_causal_learn": "RCoT", "kci_rbf_median": "Dense median KCI",
    "g2_stratified_asymptotic": "Asymptotic G²", "g2_stratified_perm": "Permutation G²",
    "dg_lrt_tetrad": "DG LRT", "gfcm_author": "GFCM", "ffci_tetrad": "FFCI",
    "kci_rbf_delta": "RBF × equality KCI",
}
SHARED_PANELS = {
    "continuous": ("Continuous inputs", "Design",
                   "Only two variables affect the endpoints. In the linear design their contributions to "
                   "marginal covariance nearly cancel. Ignoring Z gives 24 rejections in 240 draws. "
                   "All four dimensions reuse the same endpoints. See the [paired sign reversal]"
                   "(../../results/sign-extension/README.md) for stronger marginal association.\n\n"
                   "**KCI depends on its configuration.** At 100 conditioning variables in the linear design, "
                   "dense median KCI rejected 240 of 240 nulls and empirical causal-learn KCI rejected 3. "
                   "The latter uses causal-learn 0.1.4.8. The implementations differ in preprocessing "
                   "as well as bandwidth. "
                   "[Post hoc rates and intervals](../../results/kci-dimension/rates.csv) · "
                   "[40 configurations](../../results/kci-dimension/README.md) · [Six dense KCI settings near 5%]"
                   "(../../results/kci-screen/README.md) · [Including conservative settings](../../results/kci-conservative/README.md)"),
    "categorical": ("Categorical inputs", "Design",
                    "All variables are binary. The number of possible strata rises from four to 64. "
                    "The shared causes nearly cancel before thresholding. A Fisher Z test ignoring Z "
                    "rejected only 12 of 240 times on the endpoints shared by both rows. It uses a "
                    "Gaussian reference even here. On [2,000 fresh pairs](../../results/binary-sign/README.md), reversing one coefficient raised the control from 6.65% to 76.20%. Permutation G², DG LRT and GFCM remained between 4.65% and 5.75%."),
    "mixed": ("Mixed covariates", "X / Y",
              "The endpoints are simulated. The conditioning variables are two measurements and two "
              "nominal attributes from the [Palmer penguins data](../../extension/challenge-data/README.md)."),
}


def challenge_nulls(plan, rows):
    """Require one complete evaluation null rate per planned case and configuration."""
    expected = {(i, method): (family, n, d, DESIGNS[family][0])
                for i, (family, n, d) in enumerate(plan["cases"])
                for method in plan["panels"][DESIGNS[family][0]]}
    rates = {}
    for row in rows:
        if row["split"] != "null":
            continue
        key = int(row["case"]), row["method"]
        design = row["family"], int(row["n"]), int(row["dz"]), row["panel"]
        rate = float(row["native_rate"])
        if (key in rates or expected.get(key) != design or not 0 <= rate <= 1
                or not int(row["scheduled"]) == int(row["completed"]) == plan["evaluation"]):
            raise ValueError(f"Duplicate or invalid challenge null {key}")
        rates[key] = rate
    if rates.keys() != expected.keys() or plan["alpha"] != .05:
        raise ValueError("Expected the complete challenge panel at 5%")
    return rates


def challenge_followups(plan, rates, kci_rows, marginal_rows):
    """Match follow-ups by design and compare repeated results with the original panel."""
    cases = {i: tuple(case) for i, case in enumerate(plan["cases"])}
    kci_cases = {i for i, (family, n, _) in cases.items() if family in {"linear", "curved"} and n == 256}
    controls = {i for i, (family, _, _) in cases.items() if family in {"linear", "binary"}}

    def collect(rows, expected, estimate, count, method=None):
        values = {}
        for row in rows:
            if row["split"] != "null" or row.get("method") != method:
                continue
            i, scheduled = int(row["case"]), int(row["scheduled"])
            design = row["family"], int(row["n"]), int(row["dz"])
            rate = float(row[estimate])
            if (i in values or i not in expected or cases[i] != design or scheduled != plan["evaluation"]
                    or not 0 <= rate <= 1 or int(row[count]) / scheduled != rate):
                raise ValueError(f"Invalid follow-up null for case {i}, {method}")
            if method is not None:
                if int(row["completed"]) != scheduled:
                    raise ValueError("Incomplete KCI result")
            elif (row["panel"] != DESIGNS[design[0]][0]
                  or number(row["adjusted_rate"]) != rates.get((i, "fisher_z"))):
                raise ValueError("Mismatched marginal control")
            values[i] = rate
        if values.keys() != expected:
            raise ValueError(f"Incomplete follow-up for {method}")
        return values

    base = collect(kci_rows, kci_cases, "native_rate", "native_rejected", "base")
    if any(rates[i, "kci_rbf_median"] != value for i, value in base.items()):
        raise ValueError("The repeated dense KCI results differ from the original panel")
    empirical = collect(kci_rows, kci_cases, "native_rate", "native_rejected", "cl_empirical")
    marginal = collect(marginal_rows, controls, "marginal_rate", "marginal_rejections")
    return empirical, marginal


def network_examples(panel, methods, design, rows):
    """Give the observed maximum for each overlapping method and name its setting."""
    expected = {(c["id"], n) for c in design["cases"] if c["panel"] == panel for n in design["n"]}
    maxima = []
    for method in methods:
        if method not in design["panels"][panel]:
            continue
        cells = {}
        for row in rows:
            if row["panel"] != panel or row["method"] != method:
                continue
            key = row["case"], int(row["n"])
            tried, ok, rejected = (int(row[k]) for k in ("null_queries", "null_ok", "null_rejections"))
            if key in cells or not (0 <= rejected <= ok == tried and tried > 0):
                raise ValueError(f"Invalid fixed null counts for {method} on {key}")
            cells[key] = rejected / tried
        if set(cells) != expected:
            raise ValueError(f"Incomplete network panel for {method}")
        case, n = max(cells, key=cells.get)
        maxima.append(f"{SHORT_NAMES[method]} {cells[case, n]:.1%} ({case.upper()}, n = {n:,})")
    return ("**Highest observed null rejection on fitted networks, including order 0 where available.** "
            + " · ".join(maxima) + ". [Counts and intervals](../../results/networks/methods.csv) · "
            "[Marginally d-connected pairs](../../results/networks/adjustment/README.md)")


# The balanced kernel and the median-XY hybrid have no matching catalog rows.
SIGN_METHODS = {
    "fisher_all": ("Fisher Z", "fisher_z"),
    "gcm_linear": ("OLS GCM", "gcm_linear"),
    "gcm_krr": ("Kernel ridge GCM", "gcm_krr"),
    "rcot_causal_learn": ("RCoT", "rcot_causal_learn"),
    "kci_causal_learn": ("Empirical causal-learn KCI", "kci_causal_learn"),
    "cl_median_xy": ("Causal-learn KCI, median XY", None),
    "balanced_wide_1_gamma": ("Benchmark KCI, balanced, Z width ×2, ridge 1", None),
}


SIGN_DEFAULTS = {"gfcm_author": ("GFCM", "gfcm_author"), "ffci_tetrad": ("FFCI", "ffci_tetrad")}


def paired_nulls(plan, rows, methods=SIGN_METHODS):
    """Validate both signs at every dimension before associating any rates with a catalog ID."""
    dimensions = [*plan["dimensions"], plan["prior_dz"]]
    if (dimensions != [2, 3, 20, 50, 100] or plan["cases"] != ["cancellation", "reinforcement"]
            or plan["n"] != 256 or plan["alpha"] != .05 or plan["null_draws"] != 2000
            or set(plan["methods"]) != methods.keys()):
        raise ValueError("Unexpected paired linear design")
    remaining = {(m, d, i) for m in methods for d in dimensions for i in (0, 1)}
    rates = {m: {} for m in methods}
    for row in rows:
        m, d, i = row["method"], int(row["dz"]), int(row["case"])
        key = m, d, i
        rejected = int(row["rejections"])
        if (key not in remaining or row["design"] != plan["cases"][i] or row["split"] != "null"
                or not int(row["scheduled"]) == int(row["completed"]) == plan["null_draws"]
                or int(row["failures"]) or not 0 <= rejected <= plan["null_draws"]
                or float(row["rate"]) != rejected / plan["null_draws"]):
            raise ValueError(f"Invalid paired null row {key}")
        remaining.remove(key)
        rates[m][d, i] = float(row["rate"])
    if remaining:
        raise ValueError("Incomplete paired null rates")
    return rates


def paired_panel(owners):
    folder = ROOT / "results/sign-dimensions"
    manifest = (ROOT / "suites/sign-dimensions.json").read_bytes()
    source = folder / "rates.csv"
    receipt = json.loads((folder / "summary.json").read_bytes())
    if (sha256(manifest).hexdigest() != receipt["manifest"]
            or sha256(source.read_bytes()).hexdigest() != receipt["tables"]["rates.csv"]):
        raise ValueError("Paired null inputs differ from the published study")
    plan = json.loads(manifest)
    rows = read_csv(source)
    rates = paired_nulls(plan, rows)
    dimensions = [*plan["dimensions"], plan["prior_dz"]]
    lines, paired = [], {}
    defaults = ROOT / "results/sign-defaults"
    extra = json.loads((ROOT / "suites/sign-defaults.json").read_bytes())
    pin = json.loads((defaults / "summary.json").read_bytes())
    if (sha256((defaults / "rates.csv").read_bytes()).hexdigest() != pin["tables"]["rates.csv"]
            or sha256((ROOT / "suites/sign-defaults.json").read_bytes()).hexdigest() != pin["manifest"]
            or extra["prior_manifest_sha256"] != receipt["manifest"]
            or extra["prior_archive_sha256"] != receipt["archive_sha256"]
            or extra["dimensions"] != dimensions or extra["seed"] != plan["seed"]):
        raise ValueError("Different paired data for the two defaults")
    extra.update(dimensions=dimensions[:-1], prior_dz=dimensions[-1])
    rates.update(paired_nulls(extra, read_csv(defaults / "rates.csv"), SIGN_DEFAULTS))
    for m, (name, method) in (SIGN_DEFAULTS | SIGN_METHODS).items():
        if method is not None:
            paired[method] = rates[m]
            name = f"[{name}]({owners[method]}.md#{anchor(method)})"
        lines.append([name, *(f"{rates[m][d, 0]:.2%} / {rates[m][d, 1]:.2%}" for d in dimensions)])
    table = md_table(["Configuration", *(f"d = {d}" for d in dimensions)], lines)
    example = next(r for r in rows if r["method"] == "kci_causal_learn" and r["dz"] == "3" and r["case"] == "0")
    text = f"""#### Linear nulls under both signs

**Each cell gives near cancellation / reinforcement.** In a separate study, each configuration used the same 2,000 pairs of linear Gaussian datasets per dimension at n = 256. Conditional independence holds under both signs. One coefficient changes sign within each pair. Only two covariates affect the endpoints. Adding columns leaves the endpoints fixed.

{table}

**Similar rates can both exceed 5%.** At d = 3, empirical causal-learn KCI rejected {example['rejections']} of 2,000 nulls under near cancellation (pointwise 95% Wilson interval {float(example['rate_lo']):.2%}–{float(example['rate_hi']):.2%}). These fixed queries do not measure errors in an adaptive graph search.

**With GP fitting**, causal-learn KCI rejected [5.20% / 4.75% at d = 3](../../results/gp-sign/README.md). This configuration was only evaluated at d = 3 in the paired study. Median elapsed time was about 3.4 seconds.

**The KCI rows use different kernels.** Median XY uses median widths for (X, Z) and Y with an empirical width for Z. The final row uses the benchmark's dense implementation, scales Z by 1/√d in the joint kernel and uses a Gamma reference. The [six settings near 5% in the earlier screen](../../results/kci-screen/README.md) all used this dense implementation with ridge 1 across three kernel choices and two null approximations.

**Settings and sample size.** Compare [fixed and cross-validated regression penalties](../../results/paired-grid/cv/README.md), [GCM and RCoT at n = 1,024](../../results/paired-grid/size/README.md) and [FFCI after permuting Z](../../results/sign-defaults/permutation/README.md). These follow-ups do not enter the ratings.

[Counts and intervals](../../results/sign-dimensions/rates.csv) · [Paired differences](../../results/sign-dimensions/README.md) · [GFCM and FFCI defaults](../../results/sign-defaults/README.md) · [Design](../sign-dimensions-plan.md)"""
    return text, paired


def fresh_panels(plan, owners):
    """Tables and ranges use the same rows, separate from the historical rating inputs."""
    rates = challenge_nulls(plan, read_csv("results/challenge-v2/rates.csv"))
    empirical, marginal = challenge_followups(plan, rates, read_csv("results/kci-dimension/rates.csv"),
                                             read_csv("results/size-selection/challenge-marginal.csv"))
    sections = []
    summaries = defaultdict(list)
    sign_table, paired = paired_panel(owners)
    network_plan = json.loads((ROOT / "suites/networks.json").read_bytes())
    network_rows = read_csv(f"{NETWORKS}/methods.csv")
    for kind, (heading, label, note) in SHARED_PANELS.items():
        methods = plan["panels"][kind]
        cases = [(i, DESIGNS[family][1], n, d) for i, (family, n, d) in enumerate(plan["cases"])
                 if DESIGNS[family][0] == kind]
        titles = [f"[{SHORT_NAMES[m]}]({owners[m]}.md#{anchor(m)})" for m in methods]
        rows = [[name, n, d, *(f"{rates[i, m]:.1%}" for m in methods)] for i, name, n, d in cases]
        slug = heading.lower().replace(" ", "-")
        if kind == "continuous":
            titles.append("[Empirical KCI](kci.md#kci-causal-learn)<br>Post hoc")
            for (i, *_), row in zip(cases, rows):
                row.append(f"{empirical[i]:.2%}" if i in empirical else "—")
            summaries["kci_causal_learn"].append((kind, slug, rate_range(empirical.values(), 2), len(empirical)))
        if kind in ("continuous", "categorical"):
            titles.append("[Ignoring Z](../../results/size-selection/challenge-marginal.csv)<br>Control")
            for (i, *_), row in zip(cases, rows):
                row.append(f"{marginal[i]:.1%}" if i in marginal else "—")
        if kind == "mixed":
            baseline = read_csv("results/mixed-marginal/rates.csv")
            if [(int(r["case"]), r["family"]) for r in baseline] != [(i, plan["cases"][i][0]) for i, *_ in cases]:
                raise ValueError("Changed mixed control panel")
            titles.append("[Ignoring Z](../../results/mixed-marginal/README.md)<br>Control")
            for r, row in zip(baseline, rows, strict=True):
                if not int(r["scheduled"]) == int(r["completed"]) == 240:
                    raise ValueError("Incomplete mixed control")
                row.append(f"{int(r['rejections']) / 240:.1%}")
        sections.extend([f"### {heading}", note, md_table((label, "n", "d", *titles), rows)])
        sections.append(network_examples(kind, methods, network_plan, network_rows))
        if kind == "continuous":
            sections.append(sign_table)
        for method in methods:
            span = rate_range([rates[i, method] for i, *_ in cases])
            summaries[method].append((kind, slug, span, len(cases)))
    return "\n\n".join(sections), summaries, paired


def profile_page(profile, catalog, by_method, diffs, extras, graph_rates, resources, stability, fresh, paired,
                 additional):
    body = [
        f"# {profile['title']}",
        "[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · "
        "[Compare all configurations](README.md#compare-configurations) · "
        "[Historical power grades](README.md#historical-power-grades) · "
        "[Rating rules](README.md#how-to-read-the-ratings)",
        "## When to try it",
        profile["fit"],
        f"**Working model or statistic.** {profile['structure'].rstrip('.')}.",
        "## Evidence from the benchmark",
        f"**Strengths.** {profile['strengths']}",
        f"**Limitations.** {profile['limitations']}",
        " · ".join(link(item["label"], item["path"]) for item in profile["evidence"]),
        f"**Tuning.** {profile['sensitivity_note']}",
        "## Results by configuration and input type",
        "The tables cover the earlier standalone simulations and external network queries. "
        "The historical size symbol summarizes eligible null settings at 5%. The median power, difference "
        "in percentage points from the matched family median, repeat percentages and omissions use "
        "the original ratings. [Individual rates and completion counts](evidence.csv)",
        SCREEN,
    ]
    body.append(STABILITY)
    if profile["slug"] == "fastkci":
        body.insert(body.index("## Evidence from the benchmark") + 1,
                    "**Implementation.** These results apply to causal-learn 0.1.4.8. It uses unnormalized "
                    "within-partition traces and averages the spectral draws elementwise. "
                    "[Section 4 of the manuscript](../../docs/implementation.md#what-the-packages-run) "
                    "specifies a normalized trace and a mixture CDF. The benchmark did not evaluate that version.")
    if profile["slug"] in ("gfcm", "mxm"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**Small mixed networks.** At n = 100 and 250, MXM MM recovered more true edges than "
                    "GFCM on SANGIOVESE and MEHRA. On MEHRA, MXM MM rejected 10.6% of completed fixed null "
                    "queries at both sizes. At n = 2,000 it completed only 18 of 48 searches there. "
                    "[Recall, null rejection and completion](../../results/networks/by-size/README.md"
                    "#what-changed-on-these-mixed-networks)")
    if profile["slug"] in ("kci", "rcit", "rcot", "gcm", "crt"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**Shared nonlinear parent.** Compare [native Type I error and power in both directions]"
                    "(../../results/shared-parent/README.md) for four settings on the same samples. "
                    "Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) "
                    "on the same covariates. Check the attained null rejection after calibration. The [tuning overview]"
                    "(../../results/sensitivity/coverage.md) covers four other designs.")
    if profile["slug"] in ("rcot", "gcm", "kci"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**Larger graph samples.** At n = 1,024 compare [RCoT with 25 and 100 features]"
                    "(../../results/frequency/large-rcot/README.md) with empirical KCI, kernel ridge GCM "
                    "and stopping after marginal HSIC. All used the same 48 graphs.")
    if profile["slug"] == "kci":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Changing the bandwidth on Z alone.** See the [prediction on 48 new graphs]"
                    "(../../results/frequency/width-prediction/README.md). The [lower HSIC thresholds]"
                    "(../../results/frequency/baseline/lower/README.md) show why the marginal comparison "
                    "depends on the threshold grid.")
    if profile["slug"] in ("wgcm", "gcm", "kci"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**When does weighted GCM help?** Compare [WGCM, unweighted GCM and median KCI]"
                    "(../../results/shared-parent/weighted/README.md) on the same samples. "
                    "WGCM uses additive regression and GCM uses kernel ridge regression here. "
                    "Both the regression and the statistic change.")
    if profile["slug"] in ("rcit", "rcot", "kci", "gcm"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**What does conditioning add?** Compare with stopping at HSIC on [sine and cosine]"
                    "(../../results/frequency/baseline/README.md) and [tanh graphs]"
                    "(../../results/frequency/monotone/screen/README.md). "
                    "The [pilot comparison](../../results/frequency/pilot/README.md) selects a setting "
                    "on separate labeled graphs.")
        body.insert(body.index("## Results by configuration and input type"),
                    "**Settings in graph search.** Compare [direct edge recall and fixed nulls]"
                    "(../../results/frequency/selector/README.md), [orientation errors]"
                    "(../../results/frequency/settings/orientation/README.md) and "
                    "[new monotone graphs](../../results/frequency/monotone/README.md). "
                    "The RCIT and RCoT comparisons use 25 and 100 conditioning features.")
    if profile["slug"] in ("kci", "gcm"):
        body.insert(body.index("## Results by configuration and input type"),
                    "**PC-Stable on nonmonotone additive equations.** The [paired searches]"
                    "(../../results/frequency/README.md) compare empirical KCI and kernel ridge GCM with the "
                    "same marginal test. Compare [n = 256 and 1,024](../../results/frequency/size/README.md) "
                    "at the same search threshold and parent function. At n = 256 and frequency .4, "
                    "[changing KCI configuration](../../results/frequency/balanced/README.md) changed "
                    "the sign of the difference at α = .10. Check [fixed nulls by conditioning order]"
                    "(../../results/frequency/nulls/README.md) and [penalty selection in PC-Stable]"
                    "(../../results/frequency/cv/README.md). The [collider comparison]"
                    "(../../results/collider-baselines/README.md) addresses a separate decision.")
    if profile["slug"] == "gcm":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Choosing a regression penalty.** At n = 256 and 100 covariates, [five-fold "
                    "cross-validation](../../results/paired-grid/cv/README.md) gave 6.00% and 39.40% "
                    "rejection under two linear Gaussian nulls. On the second null, [also choosing width]"
                    "(../../results/paired-grid/model/README.md) gave 34.35% and adding lasso to the "
                    "candidate set gave 8.05%. The [larger samples]"
                    "(../../results/paired-grid/size/README.md) compare two fixed penalties only.")
        body.insert(body.index("## Results by configuration and input type"),
                    "**What dependence remains?** Kernel ridge GCM had high power for "
                    "[correlated innovations](../../results/direction/README.md) after nonlinear adjustment. "
                    "Even direct edges can have [weak residual covariance](../../results/residual-signal/README.md) "
                    "when parent values enter through sine and cosine. "
                    "[Four ridge penalties in PC-Stable](../../results/graph-penalty/README.md)")
    if profile["slug"] == "kci":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Conditioning dimension.** Compare [40 width, ridge and null configurations]"
                    "(../../results/kci-dimension/README.md) and the GP pilot. At 100 covariates the "
                    "benchmark's dense balanced kernel with doubled Z width, ridge 1 and a Gamma reference "
                    "rejected 4.55% of nulls under near cancellation and 57.40% under reinforcement. "
                    "Empirical causal-learn KCI rejected 0.65% and 7.15% on those same draws. "
                    "[Paired comparison and repeated tuning](../../results/kci-controls/README.md). "
                    "These follow-up results are separate from the ratings.")
        body.insert(body.index("## Results by configuration and input type"),
                    "**Conservative settings.** With 100 covariates, causal-learn KCI with median widths on "
                    "the joint input and Y and an empirical width on Z rejected 0.40% and 2.90% of nulls under "
                    "cancellation and reinforcement. Power against a positive innovation correlation of 3/16 "
                    "was 25.10% and 61.55%. At 20 covariates its earlier linear and curved null rates were "
                    "20.83% and 21.67%. [All 22 settings and their power](../../results/kci-conservative/README.md) "
                    "· [Dimension comparison](../../results/kci-dimension/rates.csv)")
    if profile["slug"] == "rcot":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Conditioning features.** At n = 1,024 and 100 covariates, the causal-learn port "
                    "rejected 99.75% of the reinforcement nulls with 25 features and 88.40% with 100. "
                    "[Both signs and both sample sizes](../../results/paired-grid/size/README.md)")
    if profile["slug"] == "ffci":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Continuous inputs.** The pinned Tetrad delegate used seed 1729. "
                    "[Permuting the 100 conditioning columns](../../results/sign-defaults/permutation/README.md) "
                    "changed 396 of 2,000 decisions under reinforcement. The intervals condition on that seed.")
        body.insert(body.index("## Results by configuration and input type"),
                    "**Search completion.** On ALARM, FFCI completed 15, 17, 37, 47 and 48 of 48 PC-Stable "
                    "searches at n = 100, 250, 500, 1,000 and 2,000. At n = 100 it returned 544 of 576 "
                    "fixed null answers (94.4%). This falls below the 95% completion threshold for the "
                    "network range. [All search and fixed-query counts](../../results/networks/methods.csv)")
    if profile["slug"] == "fisher-z":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Linear adjustment.** With all 100 covariates, Fisher Z rejected 5.40% of "
                    "null draws in each of two linear Gaussian designs and 27.25% with curved means. "
                    "The [paired sign change](../../results/kci-controls/README.md) also compares "
                    "adjustment for the two known causes and no adjustment. These results are separate "
                    "from the ratings.")
    if len(profile["ids"]) > 1:
        body.append(" · ".join(f"[`{method}`](#{anchor(method)})" for method in profile["ids"]))
    if any(r.path == NETWORK_RANKS for method in profile["ids"] for r in by_method[method]):
        body.append("Network rates include order 0 where available. For nonempty conditioning sets, "
                    "compare [orders 1–2](README.md#compare-configurations) with "
                    "[marginally d-connected pairs](../../results/networks/adjustment/README.md). "
                    "Network power summaries use [inclusive ranks](network-ranks.csv). "
                    "The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original "
                    "fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)")
    for method in profile["ids"]:
        config = catalog[method]
        records = by_method[method]
        body.extend([
            f'<a name="{anchor(method)}"></a>\n\n### {config["label"]}',
            f"`{method}` · {config['backend'].replace('; ', '. ')} · Minimum conditioning variables {config['minimum_conditioning_size']}.",
            config["settings"].replace("; ", ". ").rstrip(".") + ".",
        ])
        if config["oracle"] == "True":
            body.append("This oracle comparison requires a known conditional law for X given Z.")
        if method in additional:
            body.append("**Native Type I error in separate follow-ups.** "
                        + " · ".join(additional[method]) + ". Brackets count settings. "
                        "[Designs and sample sizes](README.md#compare-configurations)")
        if fresh[method]:
            ranges = [f"[{span} across {count} {kind} settings](README.md#{slug})"
                      for kind, slug, span, count in fresh[method]]
            if method == "kci_causal_learn":
                body.append(f"**Post hoc comparison on 240 nulls per setting.** Native Type I error was {ranges[0]}. "
                            "This empirical bandwidth configuration joined the comparison after the "
                            "original evaluation. At n = 256 with 50 conditioning variables in the linear "
                            "design, calibrated power against the stronger local alternative was 69.6% "
                            "for empirical KCI and 32.1% for dense median KCI. Attained Type I error after "
                            "calibration was 6.25% and 4.58%, respectively. "
                            "[Rates and intervals](../../results/kci-dimension/rates.csv)")
            else:
                body.append("**Original shared panel with 240 nulls per setting.** Native Type I error was "
                            + " and ".join(ranges) + ". "
                            "[Designs and findings](../../results/challenge-v2/README.md) · "
                            "[Per-case estimates and intervals](../../results/challenge-v2/rates.csv)")
        if method == "kci_causal_learn_gp":
            body.append("**Two linear Gaussian nulls.** [At d = 3](../../results/gp-sign/README.md), "
                        "GP KCI rejected 5.20% and 4.75% in the two linear null designs, versus 12.40% and 12.95% "
                        "for empirical KCI. Allow for about 3.4 seconds per call in this run. Across 4,000 calls, "
                        "2,072 raised convergence warnings. [GP KCI and GCM on a shared nonlinear cause](../../results/shared-parent/gp/README.md) show how power depends on the regression setting and effect direction.")
            body.append("**GP fitting in seven continuous settings.** With 2, 3 or 7 covariates, GP KCI rejected "
                        "3.25–6.75% of 400 null draws per setting. Some sample sizes reused observations. "
                        "On the sign-switching copula at n = 288 and d = 7, GP and empirical KCI had native "
                        "Type I error of 3.25% and 27.25%, with power of 93.0% and 49.5%. Independent calibration "
                        "gave both 4.25% Type I error. Power was 93.5% versus 10.0%, a paired difference of "
                        "83.5 points [76.5, 90.0]. Median warm calls took 10.03 s and 47 ms. All 1,200 GP calls "
                        "returned p-values, with convergence warnings on 318. "
                        "[Rates](../../results/sensitivity/rates.csv) · [Costs](../../results/sensitivity/resources.csv)")
            body.append("Calibrated GP power was 5.0% and 4.0% on two tail alternatives at d = 3. "
                        "In a [separate linear pilot](../../results/kci-dimension/gp.csv) GP rejected 36 of 58 "
                        "completed nulls at d = 20 (two timeouts) and 60 of 60 at d = 50.")
        if method in paired:
            rates = paired[method]
            source = "sign-defaults" if method in SIGN_DEFAULTS else "sign-dimensions"
            dimensions = sorted({d for d, _ in rates})
            body.append(f"**Paired linear nulls.** The observed range of native Type I error was "
                        f"{rate_range(rates.values(), 2)} across both signs and five conditioning dimensions. "
                        "This separate study used 2,000 pairs of datasets at n = 256 per dimension. "
                        "[Compare configurations](README.md#linear-nulls-under-both-signs) · "
                        f"[Counts and intervals](../../results/{source}/rates.csv)")
            body.append(md_table(["Design", *(f"d = {d}" for d in dimensions)],
                                 [[label, *(f"{rates[d, i]:.2%}" for d in dimensions)]
                                  for i, label in enumerate(("Near cancellation", "Reinforcement"))]))
        if any(kind == "continuous" for kind, *_ in fresh[method]):
            body.append("For power against opposite directions of dependence, see the "
                        "[separate comparison of positive and negative alternatives](../../results/direction/README.md).")
        if graph_rates[method]:
            body.append(f"Native Type I error on designed-graph fixed queries was "
                        f"{rate_range(graph_rates[method])} across {len(graph_rates[method])} settings. "
                        "[See graph recovery and warm search costs](../../results/discovery/recovery.csv).")
        summary = []
        scopes = [kind for kind in PANELS if any(r.panel == kind for r in records)]
        if len(scopes) > 1:
            scopes.insert(0, "All")
        for kind in scopes:
            rows = [r for r in records if kind == "All" or r.panel == kind]
            size, power, nulls, ranked = scope(rows, diffs)
            size, power = annotate(size, power, stability[method, kind])
            native = native_sources(rows)
            actual_power = f"{100*median(r.rate for r in ranked):.1f}%" if ranked else "—"
            delta = f"{100*median(diffs[r.key] for r in ranked):+.1f}" if ranked else "—"
            summary.append((kind, native, size, power, actual_power, delta))
        if summary:
            body.append(md_table(("Inputs", "Native Type I by source", "Historical size", "Historical power grades",
                                  "Median calibrated power", "Median difference"), summary))
            notes = omission_notes(stability[method, kind] for kind in scopes)
            if notes:
                body.append("**Power by design.** " + notes)
        elif method == "crt_local_binary":
            body.append("**Separate endpoint-order study.** At n = 240 the fitted binary CRT rejected "
                        "[47 of 1,000 nulls and 112 of 600 alternatives](../../results/endpoint-order/summary.csv) "
                        "at nominal 5%. These results do not enter the historical grades.")
        elif method != "kci_causal_learn_gp":
            body.append("The rating sources have no comparable rows for this configuration.")
        if resources[method]:
            body.append("**Measured time and memory.** " + " · ".join(resources[method]))
        if method in extras:
            body.append(extras[method])
    return "\n\n".join(body) + "\n"


def evidence_csv(path, cells, diffs):
    headers = ("suite", "source_csv", "input_type", "case", "n", "method", "query_outcome",
               "strength", "calibration", "attempted", "completed", "rejection_rate",
               "interval_low", "missing_answer_low", "power_minus_family_median")
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(headers)
        for r in cells:
            writer.writerow((r.source, r.path, r.panel, r.case, r.n, r.method, r.outcome, r.strength,
                             r.mode, r.attempted, r.completed, r.rate, r.ci_low, r.all_low,
                             diffs.get(r.key)))


def rank_evidence(cells, ranks):
    original = {r.key: r for r in cells if r.source == "External networks" and r.mode == "calibrated"}
    replacements = {}
    for row in ranks:
        old = original.get(row.key)
        if (old is None or row.key in replacements or old.panel != row.panel
                or (old.attempted, old.completed) != (row.attempted, row.completed)):
            raise ValueError(f"Rank comparison changed the network schedule: {row.key}")
        replacements[row.key] = row
    if original.keys() != replacements.keys():
        raise ValueError("Incomplete network rank comparison")
    return [replacements.get(r.key, r) for r in cells]


def compare_ratings(path, by_method, rank_diffs, original_diffs):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("method", "input_type", "inclusive_rank_grade", "inclusive_rank_count",
                         "original_grade", "original_count"))
        for method, cells in by_method.items():
            network_panels = {r.panel for r in cells if r.path == NETWORK_RANKS}
            if not network_panels:
                continue
            for kind in ("All", *sorted(network_panels)):
                rows = [r for r in cells if kind == "All" or r.panel == kind]
                result = [method, kind]
                for diffs in (rank_diffs, original_diffs):
                    differences = [diffs[r.key] for r in rows if r.key in diffs]
                    result.extend([power_grade(differences), len(differences)])
                writer.writerow(result)


def render(destination):
    catalog = {r["id"]: r for r in read_csv("results/typed-mixed/catalog/implementations.csv")}
    # Keep the historical configuration ID and link while labeling the measured implementation.
    fastkci = catalog["fastkci_author"]
    fastkci["label"] = "FastKCI (causal-learn 0.1.4.8)"
    fastkci["settings"] = fastkci["settings"].replace("author package defaults: ", "The port uses ")
    contents = json.loads((GUIDE / "profiles.json").read_text(encoding="utf-8"))
    profiles, extras = contents["families"], contents.get("configuration_notes", {})
    # Earlier releases pin the original input for historical grade calculations.
    crt = next(r for r in profiles if r["slug"] == "crt")
    crt["configuration_sensitivity"]["crt_local_kde"] = "Four neighborhood settings"
    crt["sensitivity_note"] = (
        "The [local KDE comparison](../../results/sensitivity/coverage.md) varied the neighborhood "
        "exponent from 0.3 to 0.9. The endpoint-order study changed the resampled endpoint and the "
        "fitted conditional model together. Both used 199 resamples."
    )
    owners = validate(profiles, catalog)
    if not extras.keys() <= catalog.keys():
        raise ValueError("A configuration note has no catalog entry")
    original = [*standalone_cells(), *network_cells()]
    cells = rank_evidence(original, calibrated_network_cells(NETWORK_RANKS, "inclusive_rank"))
    seen = set()
    by_method = {method: [] for method in catalog}
    for r in cells:
        if r.key in seen:
            raise ValueError(f"Duplicate evidence row {r.key}")
        seen.add(r.key)
        by_method[r.method].append(r)
    oracles = {method for method, cfg in catalog.items() if cfg["oracle"] == "True"}
    diffs = reference_differences(cells, owners, oracles)
    original_diffs = reference_differences(original, owners, oracles)
    destination.mkdir(parents=True, exist_ok=True)
    graph_rates = graph_null_rates()
    resources = resource_tables()
    plan = json.loads((ROOT / "suites/challenge-v2.json").read_text(encoding="utf-8"))
    shared, fresh, paired = fresh_panels(plan, owners)
    additional = additional_nulls()
    stability = stability_rows(read_csv("results/rating-stability/stability.csv"),
                               read_csv("results/rating-stability/omit-design.csv"))
    stability = screening_rows(stability, read_csv("results/size-selection/grades.csv"))
    guide = index(profiles, catalog, by_method, diffs, graph_rates, stability, plan, shared, fresh, paired, additional)
    (destination / "README.md").write_text(guide, encoding="utf-8")
    for profile in profiles:
        (destination / f"{profile['slug']}.md").write_text(
            profile_page(profile, catalog, by_method, diffs, extras, graph_rates, resources, stability, fresh, paired,
                         additional),
            encoding="utf-8")
    # The frozen common-panel manifest pins this original evidence file.
    evidence_csv(destination / "evidence.csv", original, original_diffs)
    evidence_csv(destination / "network-ranks.csv", (r for r in cells if r.path == NETWORK_RANKS), diffs)
    compare_ratings(destination / "power-by-rule.csv", by_method, diffs, original_diffs)
    return len(catalog), len(profiles), len(cells)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, nargs="?", default=GUIDE)
    args = parser.parse_args()
    methods, families, evidence = render(args.destination)
    print(f"Built {families} pages for {methods} configurations using {evidence} evidence rows.")
