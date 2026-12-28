"""Regenerate the method comparison guide from published benchmark results."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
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


def rate_range(rates):
    if not rates:
        return "—"
    low, high = f"{100 * min(rates):.1f}", f"{100 * max(rates):.1f}"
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

Choose a query type, then open the method page to see which conditions were measured. Check Type I error and failed calls before comparing power and cost. Method pages include suggested use cases, limitations, benchmark settings, and links to the results.

**Native Type I error at 5%** uses ○ for near the target across eligible settings, △ for other patterns, and × for observed overrejection. **Calibrated power** uses inclusive reference ranks across all rating suites. The comparison is relative to other methods on the same alternative. Brackets count null settings for size and matched alternatives for power. A dash indicates insufficient evidence. [Rating rules](#how-to-read-the-ratings) · [How ties affect the comparison](../../results/networks/rank-calibration/README.md)

[Choose by the types of X, Y, and Z](../methods.md#choose-a-ci-test) · [Calibrated power on common conditions](../../results/common-panel-power/README.md) · [Runtime and memory](../../results/README.md#time-and-memory) · [Discovery results](../../results/README.md#causal-discovery)

{stability}

Of the 29 overall power grades, seven met both the repeat and design count thresholds. **Five of those seven changed from Variable to Standard when one design was omitted.** [See which designs mattered](../../results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

The [new standalone panels](../../results/challenge-v2/README.md) and [larger graph comparisons](../../results/large-graphs/README.md) are separate evaluations. They do not contribute to these ratings.

## Compare configurations

"""

RUBRIC = """## How to read the ratings

**Native size at nominal 5%.** ○ means every eligible null estimate was between 2.5% and 7.5%. × flags at least one setting where rejection was at least 10% even if every failed call is counted as a nonrejection, with a pointwise 95% lower interval above 5% among valid answers. △ covers other patterns, including conservative rates. An eligible row has at least 95% completion. A symbol can summarize a single setting. The designed-graph range comes from [fully completed fixed-query trials in the PC-Stable and FCI study](../../results/discovery/recovery.csv).

**Power after calibration.** We compare the same alternative at the same strength, sample size, and query workload within each run. A configuration needs complete null and alternative results and an attained calibrated Type I error from 2.5% to 7.5%. At least three eligible method families must be present. The reference is the median of their family medians. Strong and Weak mean the median power difference is at least +10 or at most −10 percentage points. Standard covers the middle. Variable takes precedence when both a gain and a loss reach 10 points across the comparisons. — means fewer than two comparisons or unavailable evidence. Oracle tests are excluded from the rankings. Relative power can be high when absolute power is low.

**Ties and coverage.** A reference p-value tied with the test p-value counts against rejection. When many values tie at the minimum, the smallest attainable rank can exceed 5%. External networks use pooled reference queries from other draws of the same fitted network. These queries can share observations. The [comparison by calibration rule](power-by-rule.csv) shows grades and comparison counts under inclusive ranks and the original fractional boundary on networks.

Each configuration can receive its rating from a different set of alternatives. For comparisons on the same eligible conditions, see the [network panels under both rules](../../results/networks/rank-calibration/README.md) and [standalone panels](../../results/common-panel-power/README.md).

**Working assumptions and settings.** Read the working-model column for assumptions such as joint Gaussianity, a regression model, or a known conditional law. A Gaussian kernel specifies similarity between observations. The settings column shows choices the benchmark fixes or estimates automatically.

**Sensitivity.** The labels summarize method-family evidence. Sensitive or Varies by scenario indicates observed changes across settings. Limited comparison means the guide has a narrow setting or implementation contrast. Unmeasured indicates a lack of controlled tuning evidence in this guide. No tuning refers to the measured configuration.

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
    def label(value, metric):
        grade = row[f"observed_{metric}_grade"]
        if value.split()[0] != grade:
            raise ValueError(f"Ratings and stability inputs disagree for {row['method']}")
        if grade == "—":
            return value
        agreement = float(row[f"{metric}_same_grade"])
        designs = int(row[f"{metric}_designs"])
        flag = " †" if agreement < .80 or designs < 2 else ""
        return f"{value}{flag}<br>{agreement:.2%} repeat"
    result = label(power, "power")
    if row["observed_power_grade"] != "—":
        result += "<br>" + omission_label(row)
    return label(size, "native"), result


STABILITY = ("**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. "
             "**†** flags a rating based on one design or repeated in fewer than 80% of samples. "
             "A high percentage can also reflect consistent overrejection.\n\n"
             "**Power grades after omitting one design.** We remove each contributing generator group or fitted "
             "network in turn. Fractions count omissions that changed the grade or left too few comparisons "
             "(unrated). *Same* means every omission preserved the grade. "
             "[Results by design](../../results/rating-stability/omit-design.csv) · "
             "[How to interpret the counts](../../results/rating-stability/README.md)")


def index(profiles, catalog, by_method, diffs, graph_rates, stability):
    rows = []
    for profile in profiles:
        for method in profile["ids"]:
            records = by_method[method]
            measured = "/".join(kind for kind in PANELS if any(r.panel == kind for r in records)) or "—"
            title = f"[{catalog[method]['label']}]({profile['slug']}.md)"
            size, power, _, _ = scope(records, diffs)
            size, power = annotate(size, power, stability[method, "All"])
            sensitivity = profile.get("configuration_sensitivity", {}).get(method, profile["sensitivity"])
            settings = profile.get("configuration_settings", {}).get(method, profile["settings"])
            rows.append((title, measured, profile["structure"], settings,
                         sensitivity, size, rate_range(graph_rates[method]), power))
    return INTRO.format(stability=STABILITY) + md_table(("Configuration", "Measured inputs", "Working model or statistic",
                             "Settings to check", "Tuning sensitivity", "Native size in rating suites",
                             "Type I on designed graphs",
                             "Calibrated power"), rows) + "\n\n" + RUBRIC


def fresh_panels():
    """Keep the public evaluation separate from the original grading data."""
    nulls = defaultdict(list)
    for row in read_csv("results/challenge-v2/rates.csv"):
        if row["split"] == "null":
            nulls[row["method"], row["panel"]].append(row)
    summaries = defaultdict(list)
    for (method, panel), rows in sorted(nulls.items()):
        rates = rate_range([float(r["native_rate"]) for r in rows])
        summaries[method].append(f"{rates} across {len(rows)} {panel} settings")
    return summaries


def profile_page(profile, catalog, by_method, diffs, extras, graph_rates, resources, stability, fresh):
    body = [
        f"# {profile['title']}",
        "[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)",
        "## When to try it",
        profile["fit"],
        f"**Working model or statistic.** {profile['structure'].rstrip('.')}.",
        "## Evidence from the benchmark",
        f"**Strengths.** {profile['strengths']}",
        f"**Limitations.** {profile['limitations']}",
        " · ".join(link(item["label"], item["path"]) for item in profile["evidence"]),
        f"**Tuning.** {profile['sensitivity_note']}",
        "## Results by configuration and input type",
        "The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.",
    ]
    body.append(STABILITY)
    if profile["slug"] == "kci":
        body.insert(body.index("## Results by configuration and input type"),
                    "**Conditioning dimension.** Compare [40 width, ridge and null configurations]"
                    "(../../results/kci-dimension/README.md) and the GP pilot. At 100 covariates, "
                    "changing the sign of one linear coefficient raised Type I error from 4.55% to "
                    "57.40% for Balanced KCI with doubled Z width and ridge 1. "
                    "[Paired comparison and repeated tuning](../../results/kci-controls/README.md). "
                    "These follow-up results are separate from the ratings.")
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
        body.append("For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). "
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
        summary = []
        for kind in PANELS:
            rows = [r for r in records if r.panel == kind]
            if not rows:
                continue
            size, power, nulls, ranked = scope(rows, diffs)
            size, power = annotate(size, power, stability[method, kind])
            native = rate_range([r.rate for r in nulls])
            actual_power = f"{100*median(r.rate for r in ranked):.1f}%" if ranked else "—"
            delta = f"{100*median(diffs[r.key] for r in ranked):+.1f}" if ranked else "—"
            summary.append((kind, size, native, power, actual_power, delta))
        if summary:
            body.append(md_table(("Inputs", "Native size", "Native Type I error range", "Calibrated power",
                                  "Median calibrated power", "Median difference"), summary))
            scopes = [r[0] for r in summary]
            if len(scopes) > 1:
                scopes.insert(0, "All")
            notes = omission_notes(stability[method, kind] for kind in scopes)
            if notes:
                body.append("**Power by design.** " + notes)
        else:
            body.append("The rating sources have no comparable rows for this configuration.")
        if fresh[method]:
            body.append("**New evaluation, excluded from the ratings.** Native Type I error was "
                        + " and ".join(fresh[method]) + ". "
                        "[Designs and findings](../../results/challenge-v2/README.md) · "
                        "[Per-case estimates and intervals](../../results/challenge-v2/rates.csv)")
        if graph_rates[method]:
            body.append(f"Native Type I error on designed-graph fixed queries was "
                        f"{rate_range(graph_rates[method])} across {len(graph_rates[method])} settings. "
                        "[See graph recovery and warm search costs](../../results/discovery/recovery.csv).")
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
    contents = json.loads((GUIDE / "profiles.json").read_text(encoding="utf-8"))
    profiles, extras = contents["families"], contents.get("configuration_notes", {})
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
    fresh = fresh_panels()
    stability = stability_rows(read_csv("results/rating-stability/stability.csv"),
                               read_csv("results/rating-stability/omit-design.csv"))
    (destination / "README.md").write_text(index(profiles, catalog, by_method, diffs, graph_rates, stability),
                                         encoding="utf-8")
    for profile in profiles:
        (destination / f"{profile['slug']}.md").write_text(
            profile_page(profile, catalog, by_method, diffs, extras, graph_rates, resources, stability, fresh),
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
