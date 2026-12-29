"""Replay the attained-size screen on the original guide and fixed challenge panels."""

import argparse
from collections import defaultdict
import gzip
import json
from math import comb
from pathlib import Path
from statistics import median

import numpy as np

from extension import build_method_profiles as guide
from extension import rating_inputs as inputs
from extension import rating_stability as stability
from extension import common_panel_power
from extension.summarize_networks import digest, require


PLAN = guide.ROOT / "suites/size-selection.json"
CHALLENGE = "Challenge"
RULES = ("screened", "complete", "no_cutoff_ties")


def ideal(m, n):
    """Exact exclusion at 5% for independent draws from the same continuous null."""
    k = (m + 1) // 20
    lo, hi = (n + 39) // 40, 3 * n // 40
    require(k > 0 and n > 0, "Insufficient draws")
    # Interleave m reference and n evaluation labels in their pooled sorted order.
    ways = sum(comb(x + k - 1, k - 1) * comb(n - x + m - k, m - k) for x in range(lo, hi + 1))
    total = comb(n + m, m)
    return dict(rank=k, minimum=lo, maximum=hi, ideal_excluded=(total - ways) / total)


def tied(ref, values, cutoff):
    return bool(np.count_nonzero(ref == cutoff) > 1 or np.any(values == cutoff))


def boundary_tie(ref, null, alt, boundary):
    if ref is not None:
        return tied(ref, null, boundary[0]) or tied(ref, alt, boundary[0])
    for p in (0, 1):
        training, cutoff = null[1 - p::2], boundary[p, 0]
        if tied(training, null[p::2], cutoff) or tied(training, alt[p::2], cutoff):
            return True
    return False


def policies(complete, size, tie):
    return dict(screened=bool(complete and stability.in_band(size)),
                complete=complete, no_cutoff_ties=complete and not tie)


def differences(estimates, groups):
    by_family = defaultdict(list)
    for method, estimate in estimates.items():
        by_family[groups[method]].append(estimate)
    if len(by_family) < 3:
        return {}
    center = median(median(values) for values in by_family.values())
    return {m: v - center for m, v in estimates.items()}


def guide_cells(archive, protocol):
    with gzip.open(archive, "rt", encoding="utf8") as stream:
        payload = json.load(stream)
    require(payload["manifest_sha256"] == digest(guide.ROOT / "suites/rating-stability.json"),
            "Different grade schedule")
    grouped = stability.group_rows(payload["streams"], protocol, inputs.read("suites/networks.json"))
    expected = stability.evidence()
    nulls, cells = [], {}
    for (suite, case, n, panel, _, _), methods in sorted(grouped.items()):
        for method, row in sorted(methods.items()):
            key = suite, case, n, method
            network = suite == inputs.NETWORK
            null = np.asarray(row["null"], float)
            ref = None if network else np.asarray(row["reference"], float)
            cut = stability.thresholds(null[None], None if network else ref[None], .05)
            size = stability.compare_rates(expected, (*key, "null", "" if network else "0.0"),
                                           null[None], cut, .05)
            valid = bool(np.isfinite(null).all() and np.isfinite(cut).all())
            if not network:
                pool = np.concatenate([null, ref])
                nulls.append(dict(suite=suite, case=case, n=n, method=method, reference=len(ref),
                                  evaluation=len(null), complete=valid, size=size if valid else None,
                                  pooled_null_tie=(np.unique(pool).size < pool.size) if valid else None))
            for label, strength, values in row["alternatives"]:
                alt = np.asarray(values, float)
                rate = stability.compare_rates(expected, (*key, label, strength), alt[None], cut, .05)
                complete = valid and bool(np.isfinite(alt).all())
                tie = complete and boundary_tie(ref, null, alt, cut[0])
                cells[suite, case, n, label, strength, method] = dict(
                    input_type=panel, size=size if valid else None, power=rate if complete else None,
                    **policies(complete, size, tie))
    require(not expected, "Unmatched archived rates")
    return nulls, cells


def add_challenge(path, nulls, cells):
    records = guide.read_csv(path.resolve())
    base = {(r["case"], r["method"]): r for r in records if r["split"] == "null"}
    for (case, method), r in base.items():
        nulls.append(dict(suite=CHALLENGE, case=case, n=int(r["n"]), method=method,
                          reference=int(r["reference_n"]), evaluation=int(r["scheduled"]),
                          complete=True, size=float(r["rank_rate"]), pooled_null_tie=bool(int(r["pooled_null_tie"]))))
    for r in records:
        require(r["completed"] == r["scheduled"] and r["reference_completed"] == r["reference_n"],
                "Incomplete challenge stream")
        if r["split"] == "null":
            continue
        case, method = r["case"], r["method"]
        z = base[case, method]
        size = float(z["rank_rate"])
        tie = int(z["reference_at_cutoff"]) > 1 or int(z["at_cutoff"]) + int(r["at_cutoff"]) > 0
        cells[CHALLENGE, case, int(r["n"]), r["split"], "", method] = dict(
            input_type=r["panel"].title(), size=size, power=float(r["rank_rate"]),
            **policies(True, size, tie))


def exclusions(nulls, planning):
    budgets = defaultdict(list)
    for r in nulls:
        budgets[r["reference"], r["evaluation"]].append(r)
    budgets[tuple(planning)] = []
    for (m, n), rows in sorted(budgets.items()):
        valid = [r for r in rows if r["complete"]]
        distinct = [r for r in valid if not r["pooled_null_tie"]]
        yield dict(reference=m, evaluation=n, **ideal(m, n), streams=len(rows), complete=len(valid),
                   excluded=sum(not stability.in_band(r["size"]) for r in valid),
                   distinct=len(distinct), distinct_excluded=sum(not stability.in_band(r["size"]) for r in distinct))


def grades(cells, baseline):
    owners = {m: f["slug"] for f in inputs.read("docs/ci-tests/profiles.json")["families"] for m in f["ids"]}
    oracles = {r["id"] for r in guide.read_csv(inputs.CATALOG) if r["oracle"] == "True"}
    scores = defaultdict(list)
    policies = (*RULES, "relax_standalone")
    for rule in policies:
        conditions = defaultdict(dict)
        for (*key, method), cell in cells.items():
            use = rule
            if rule == "relax_standalone":
                use = "screened" if key[0] == inputs.NETWORK else "complete"
            if method not in oracles and cell[use]:
                conditions[tuple(key)][method] = cell["power"]
        for key, estimates in conditions.items():
            for method, delta in differences(estimates, owners).items():
                panel = cells[(*key, method)]["input_type"]
                for scope in ("All", panel):
                    scores[method, scope, rule].append(delta)
    for r in baseline:
        row = dict(method=r["method"], input_type=r["input_type"])
        for rule in policies:
            values = scores.pop((r["method"], r["input_type"], rule), [])
            row[rule] = guide.power_grade(values)
            row[rule + "_comparisons"] = len(values)
        require(row["screened"] == r["observed_power_grade"]
                and row["screened_comparisons"] == int(r["power_comparisons"]), f"Grade mismatch {row}")
        yield row
    require(not scores, "Missing grade scope")


def schedule():
    rosters = {r["panel"]: r["candidates"].split("|")
               for r in guide.read_csv("results/common-panel-power/coverage.csv")}
    for path in ("common-panel-power", "networks/rank-calibration"):
        for r in guide.read_csv(f"results/{path}/conditions.csv"):
            if r.get("policy", "inclusive_rank") != "inclusive_rank" or r["status"] == "unscheduled":
                continue
            if path == "common-panel-power" and r["suite"] == inputs.NETWORK:
                continue  # The earlier network table used fractional boundary weights.
            key = r["suite"], r["case"], int(r["n"]), r["alternative"], r["strength"]
            yield r["panel"], key, rosters[r["panel"]], r["population"], r["status"] == "retained"
    challenge = inputs.read("suites/challenge-v2.json")
    for r in guide.read_csv("results/challenge-v2/coverage.csv"):
        if r["split"] == "null":
            continue
        key = CHALLENGE, r["case"], int(r["n"]), r["split"], ""
        yield "challenge-" + r["panel"], key, challenge["panels"][r["panel"]], r["case"], r["retained"] == "True"


def panel_tables(cells):
    rows, summary = [], []
    panels = defaultdict(list)
    for panel, key, roster, population, retained in schedule():
        selected = {m: cells[(*key, m)] for m in roster}
        flags = {rule: all(c[rule] for c in selected.values()) for rule in RULES}
        require(flags["screened"] == retained, f"Published panel differs {panel} {key}")
        suite, case, n, alternative, strength = key
        rows.append(dict(panel=panel, suite=suite, case=case, n=n, alternative=alternative, strength=strength,
                         population=population, **flags, incomplete="|".join(m for m, c in selected.items() if not c["complete"]),
                         outside="|".join(m for m, c in selected.items() if c["complete"] and not c["screened"]),
                         tied="|".join(m for m, c in selected.items() if c["complete"] and not c["no_cutoff_ties"])))
        # Never average the three different challenge alternatives together.
        panels[panel, alternative if suite == CHALLENGE else "all"].append((population, selected, flags))
    for (panel, effect), data in panels.items():
        for rule in RULES:
            keep = [(pop, selected) for pop, selected, flags in data if flags[rule]]
            for method in data[0][1]:
                sizes, powers = defaultdict(list), defaultdict(list)
                for pop, item in keep:
                    sizes[pop].append(item[method]["size"])
                    powers[pop].append(item[method]["power"])
                size = [x for group in sizes.values() for x in group]
                summary.append(dict(panel=panel, effect=effect, rule=rule, method=method,
                                    scheduled=len(data), retained=len(keep), retained_populations=len(sizes),
                                    mean_size=common_panel_power.pooled(sizes),
                                    min_size=min(size, default=None), max_size=max(size, default=None),
                                    mean_power=common_panel_power.pooled(powers)))
    old = {(r["panel"], r["method"]): r for r in guide.read_csv("results/common-panel-power/power.csv")}
    old.update({(r["panel"], r["method"]): r
                for r in guide.read_csv("results/networks/rank-calibration/power.csv")
                if r["policy"] == "inclusive_rank"})
    for r in summary:
        if r["rule"] == "screened" and r["effect"] == "all":
            prior = old.pop((r["panel"], r["method"]))
            require(r["mean_power"] == guide.number(prior["mean_power_equal_population"])
                    and r["retained_populations"] == int(prior["retained_populations"]), f"Weight mismatch {r}")
    require(not old, "Missing panel means")
    return rows, summary


def run(archive, challenge_cells, destination):
    require(not destination.exists(), "Use a fresh destination")
    plan = inputs.read(PLAN)
    protocol = inputs.read("suites/rating-stability.json")
    for spec in (plan, protocol):
        for name, pin in spec["input_sha256"].items():
            require(digest(guide.ROOT / name) == pin, f"Changed input {name}")
    receipt = inputs.read("results/rating-stability/summary.json")
    baseline = guide.ROOT / "results/rating-stability/stability.csv"
    require(digest(archive) == receipt["compact_archive_sha256"]
            and digest(baseline) == receipt["tables"]["stability.csv"]
            and digest(challenge_cells) == plan["challenge_cells_sha256"], "Changed archive or summary")
    require(protocol["alpha"] == .05 and tuple(protocol["attained_size"]) == guide.SIZE_BAND == (.025, .075)
            and protocol["power_margin"] == guide.POWER_MARGIN, "Different rating rules")
    nulls, cells = guide_cells(archive, protocol)
    ratings = list(grades(cells, guide.read_csv(baseline)))
    add_challenge(challenge_cells, nulls, cells)
    conditions, power = panel_tables(cells)
    require(len(conditions) == 19 + 45 + 17 * 3 and len(nulls) == receipt["streams"] - 210 + 80,
            "Unexpected panel or null schedule")
    tables = {"grades.csv": ratings, "conditions.csv": conditions, "panel-power.csv": power,
              "nulls.csv": nulls, "exclusion.csv": list(exclusions(nulls, plan["planning_budget"]))}
    destination.mkdir(parents=True)
    for name, rows in tables.items():
        stability.write_table(destination / name, rows)
    result = dict(manifest_sha256=digest(PLAN), archive_sha256=digest(archive),
                  challenge_cells_sha256=digest(challenge_cells), grade_rows=len(ratings),
                  guide_rates_verified=receipt["evidence_rows"], panel_rows=len(conditions),
                  sources={p.name: digest(p) for p in map(Path, (__file__, guide.__file__, stability.__file__,
                                                                inputs.__file__, common_panel_power.__file__))},
                  tables={name: digest(destination / name) for name in tables})
    (destination / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("challenge_cells", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(run(args.archive, args.challenge_cells, args.destination))
