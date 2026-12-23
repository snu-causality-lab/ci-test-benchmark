"""Check selection and evaluation against the complete archived discovery tables."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite
from pathlib import Path
from statistics import fmean


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/discovery.json"
DESIGN = ROOT / "suites/transfer.json"
TIE = 1e-12
ARCHIVE_TOL = 5e-9 + 1e-14  # discovery summaries were rounded to eight decimals
RULES = ("fixed", "pilot", "local_fixed", "local_pilot", "uniform", "oracle")
CONTRASTS = {
    "fixed_minus_uniform": ("fixed", "uniform"),
    "pilot_minus_uniform": ("pilot", "uniform"),
    "fixed_minus_pilot": ("fixed", "pilot"),
    "fixed_minus_local": ("fixed", "local_fixed"),
    "pilot_minus_local": ("pilot", "local_pilot"),
    "fixed_minus_reference": ("fixed", "reference"),
    "pilot_minus_reference": ("pilot", "reference"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_receipts(results, discovery):
    design = json.loads(DESIGN.read_text())
    report = json.loads((results / "verification.json").read_text())
    receipt = discovery / "verification.json"
    original = json.loads(receipt.read_text())
    require(report["discovery_receipt_sha256"] == digest(receipt), "wrong discovery receipt")
    require(report["archived_input"] is (digest(receipt) == design["discovery_receipt_sha256"]),
            "archive flag disagrees with the discovery receipt")
    require(report["transfer_sha256"] == digest(DESIGN) and report["manifest_sha256"] == digest(MANIFEST),
            "manifest mismatch")
    require(design["fixed_reference"] == "gfcm_author" and design["tie_tolerance"] == TIE
            and (design["primary_training_parity"], design["reverse_training_parity"]) == (0, 1)
            and design["resamples"] == report["resamples"], "unexpected transfer settings")
    require(not original["errors"] and original["counts"]["scheduled"] == report["scheduled"] == 10560
            and report["targets"] == 50 and report["source_choices"] == 40, "incomplete inputs")
    for field in ("source_sha256", "manifest_sha256", "ordered_block_digests_sha256", "blocks",
                  "datasets", "runtime_blocks", "graph_instances", "independently_checked_labels"):
        require(report[field] == original[field], f"discovery mismatch {field}")
    for name in ("paired.csv", "recovery.csv"):
        require(digest(discovery / name) == original["tables"][name], f"discovery table mismatch {name}")
    files = [MANIFEST, ROOT / "extension/discovery.py", ROOT / "extension/discovery_models.py",
             ROOT / "extension/one_cpu.py", *sorted((ROOT / "ci_benchmark").glob("*.py"))]
    source = sha256()
    for path in files:
        source.update(str(path.relative_to(ROOT)).encode() + b"\0")
        source.update(sha256(path.read_bytes()).digest())
    require(source.hexdigest() == original["source_sha256"], "discovery code mismatch")
    code = ("transfer.py", "check_discovery.py", "check_transfer.py", "plot_transfer.py")
    require(report["code"] == {f: digest(ROOT / "extension" / f) for f in code}, "analysis code mismatch")
    require(report["tables"] == {p.name: digest(p) for p in results.glob("*.csv")}, "table hash mismatch")
    return report["tables"]


def read(path, expected, *fields, keys=("case", "n")):
    rows = {}
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        require(len(set(reader.fieldnames)) == len(reader.fieldnames), f"duplicate columns in {path}")
        for row in reader:
            key = tuple(int(row[k]) if k == "n" else row[k] for k in (*keys, *fields))
            require(key in expected and key not in rows, f"{path} unexpected or duplicate {key}")
            rows[key] = row
    require(rows.keys() == expected, f"{path} missing {sorted(expected - rows.keys())[:3]}")
    return rows


def check(row, field, expected, tolerance=TIE):
    value = float(row[field])
    context = (row["case"], row["n"]) if "case" in row else (
        row["split"], row["pool"], row.get("contrast", row.get("rule")))
    require(abs(value - expected) <= tolerance,
            f"{context} {field} is {value}, expected {expected}")


def bounds(row, prefix, lower=-1):
    lo, hi = (float(row[prefix + suffix]) for suffix in ("lo", "hi"))
    require(lower - TIE <= lo <= hi <= 1 + TIE, f"invalid interval {prefix} in {row}")


def check_sources(row, group, sources):
    require(row["group"] == group and sorted(row["sources"].split("|")) == sorted(sources or [""]),
            f"wrong group or source views for {row['case']}")


def check_methods(methods, recovery, pairs, replicates):
    """Anchor split means to published absolute levels and signed pairwise differences."""
    for key, row in methods.items():
        full = recovery[key]
        for count in ("scheduled", "live_ok", "fixed_ok"):
            require(int(full[count]) == replicates, f"incomplete discovery cell {key}")
        for half in ("even_", "odd_"):
            for count in ("live_ok", "fixed_ok"):
                require(int(row[half + count]) == replicates // 2, f"incomplete half {key}")
            for metric in ("adj_f1", "balanced", "type_i", "power"):
                require(0 <= float(row[half + metric]) <= 1, f"invalid {half + metric} in {key}")
            check(row, half + "balanced",
                  (1 - float(row[half + "type_i"]) + float(row[half + "power"])) / 2)
        for metric in ("adj_f1", "balanced", "type_i", "power"):
            pooled = (float(row["even_" + metric]) + float(row["odd_" + metric])) / 2
            check(full, metric, pooled, ARCHIVE_TOL)
        for field in ("odd_warm_wall_s", "even_peak_mib", "odd_peak_mib"):
            require(isfinite(float(row[field])) and float(row[field]) >= 0, f"invalid {field} in {key}")
        check(full, "block_max_rss_mib", max(float(row["even_peak_mib"]), float(row["odd_peak_mib"])),
              ARCHIVE_TOL)

    for (case, n, a, b), row in pairs.items():
        require(int(row["adj_f1_pairs"]) == int(row["balanced_pairs"]) == replicates,
                f"incomplete pair {case} {n} {a} {b}")
        left, right = methods[case, n, a], methods[case, n, b]
        delta = {k: float(left[k]) - float(right[k])
                 for k in ("even_balanced", "even_adj_f1", "odd_adj_f1")}
        for field, diff in delta.items():
            check(row, field, diff, ARCHIVE_TOL)
        outcome = delta["odd_adj_f1"]
        check(row, "outcome_tie", int(abs(outcome) <= TIE))
        check(row, "fixed_tie", int(abs(delta["even_balanced"]) <= TIE))
        for field, score in [("prediction", delta["even_balanced"]), ("baseline", delta["even_adj_f1"])]:
            verdict = "tie" if min(abs(score), abs(outcome)) <= TIE else (
                "agree" if score * outcome > 0 else "disagree")
            require(row[field] == verdict, f"{field} mismatch {case} {n} {a} {b}")


def select(methods, n, panel, sources, score):
    # A method belongs to the winning set if no rival beats it by more than
    # the tie tolerance on the mean paired difference across source views.
    if score is None:
        return panel

    def advantage(a, b):
        return fmean(float(methods[case, n, a][score]) - float(methods[case, n, b][score])
                     for case in sources)

    return [a for a in panel if all(advantage(b, a) <= TIE for b in panel)]


def check_target(methods, target, panel, sources, group, comparison, choices, reverse):
    case, n = target
    train, test = ("odd_", "even_") if reverse else ("even_", "odd_")
    check_sources(comparison, group, sources)
    settings = {
        "fixed": (sources, train + "balanced"),
        "pilot": (sources, train + "adj_f1"),
        "local_fixed": ([case], train + "balanced"),
        "local_pilot": ([case], train + "adj_f1"),
        "uniform": ([], None),
        "oracle": ([case], test + "adj_f1"),
    }
    f1 = {"reference": float(methods[case, n, "gfcm_author"][test + "adj_f1"])}
    best = max(float(methods[case, n, m][test + "adj_f1"]) for m in panel)
    for rule, (views, score) in settings.items():
        winners = select(methods, n, panel, views, score)
        values = [methods[case, n, m] for m in winners]
        f1[rule] = fmean(float(r[test + "adj_f1"]) for r in values)
        if rule in ("fixed", "pilot"):
            require(sorted(comparison[rule].split("|")) == sorted(winners), f"wrong {rule} {target}")
            if not reverse:
                bootstrap = []
                for m in panel:
                    item = methods[case, n, m]
                    check_sources(item, group, sources)
                    check(item, rule + "_weight", (m in winners) / len(winners))
                    check(item, rule + "_source_score", fmean(float(methods[s, n, m][score]) for s in views))
                    bootstrap.append(float(item[rule + "_bootstrap_weight"]))
                require(all(0 <= x <= 1 for x in bootstrap) and abs(sum(bootstrap) - 1) < TIE,
                        "invalid selection probabilities")
        row = choices[case, n, rule]
        require(sorted(row["winners"].split("|")) == sorted(winners), f"wrong winners {target} {rule}")
        check_sources(row, group, views)
        check(row, "adj_f1", f1[rule])
        check(row, "regret", best - f1[rule])
        require(row["tied"] == str(rule != "uniform" and len(winners) > 1), "tie flag")
        for metric in ("balanced", "type_i", "power", "warm_wall_s", "warm_cpu_s", "unique", "shd",
                       "endpoint_f1", "exact_pag", "collider_recall"):
            if not values[0].get(test + metric):
                require(not row.get(metric), f"undefined metric {metric}")
                continue
            check(row, metric, fmean(float(r[test + metric]) for r in values))
        check(row, "peak_mib", max(float(r[test + "peak_mib"]) for r in values))
        if rule != "oracle":
            for metric in ("adj_f1", "type_i", "power"):
                bounds(row, metric + "_", 0)

    differences = {}
    for field, (a, b) in CONTRASTS.items():
        differences[field] = f1[a] - f1[b]
        check(comparison, field, differences[field])
        bounds(comparison, field + "_")
        bounds(comparison, field + "_reselect_")
    return differences


def check_aggregate(results, estimates, streams):
    pools = {"all_cases", "equal_streams"} | {g for g, _ in streams.values()}
    keys = {(s, p, k) for s in estimates for p in pools for k in CONTRASTS}
    rows = read(results / "aggregate.csv", keys, keys=("split", "pool", "contrast"))
    for (split, pool, field), row in rows.items():
        groups = defaultdict(list)
        for key, values in estimates[split].items():
            group, stream = streams[key]
            if pool in ("all_cases", "equal_streams", group):
                groups[group, stream].append(values[field])
        points = [v for block in groups.values() for v in block]
        mean = fmean(map(fmean, groups.values())) if pool == "equal_streams" else fmean(points)
        check(row, "mean", mean)
        check(row, "cells", len(points))
        check(row, "positive", sum(v > TIE for v in points))
        check(row, "negative", sum(v < -TIE for v in points))
        check(row, "tied", sum(abs(v) <= TIE for v in points))
        bounds(row, "")
        bounds(row, "reselect_")
    return len(rows)


def check_summary(results, by_pool):
    rows = read(results / "summary.csv", set(by_pool), keys=("split", "pool", "rule"))
    for key, rows_in_pool in by_pool.items():
        row = rows[key]
        check(row, "cells", len(rows_in_pool))
        check(row, "ties", sum(r["tied"] == "True" for r in rows_in_pool))
        for field in ("regret", "type_i", "peak_mib"):
            check(row, "max_" + field, max(float(r[field]) for r in rows_in_pool))
        for field in ("adj_f1", "regret", "type_i", "power", "shd", "warm_wall_s", "warm_cpu_s",
                      "unique", "endpoint_f1", "exact_pag", "collider_recall"):
            if all(r.get(field) for r in rows_in_pool):
                check(row, field, fmean(float(r[field]) for r in rows_in_pool))
            else:
                require(not row.get(field), f"undefined pooled {field}")
    return len(rows)


def verify(results, discovery):
    tables = check_receipts(results, discovery)
    plan = json.loads(MANIFEST.read_text())
    targets, streams = {}, {}
    for t in plan["cases"]:
        peers = [c for c in plan["cases"] if c["panel"] == t["panel"]
                 and bool(c.get("fci")) == bool(t.get("fci")) and c["stream"] != t["stream"]]
        require(len({c["stream"] for c in peers}) == 1, f"ambiguous source for {t['id']}")
        for n in plan["n"]:
            targets[t["id"], n] = plan["panels"][t["panel"]], [c["id"] for c in peers]
            streams[t["id"], n] = ("FCI-" if t.get("fci") else "PC-") + t["panel"], t["stream"]
    cells = {(*k, m) for k, (panel, _) in targets.items() for m in panel}
    pair_keys = {(*k, a, b) for k, (panel, _) in targets.items() for a, b in combinations(panel, 2)}
    require((len(targets), len(cells), len(pair_keys), plan["replicates"]) == (50, 220, 380, 48),
            "this verifier requires the complete discovery archive")
    methods = read(results / "methods.csv", cells, "method")
    recovery = read(discovery / "recovery.csv", cells, "method")
    pairs = read(discovery / "paired.csv", pair_keys, "left", "right")
    check_methods(methods, recovery, pairs, plan["replicates"])
    estimates, by_pool = {}, defaultdict(list)
    for split, file in (("comparisons", "choices.csv"), ("reversed", "reversed_choices.csv")):
        choices = read(results / file, {(*k, r) for k in targets for r in RULES}, "rule")
        for (name, n, rule), row in choices.items():
            for pool in ("all_cases", streams[name, n][0], f"n={n}"):
                by_pool[Path(file).stem, pool, rule].append(row)
        rows = read(results / (split + ".csv"), set(targets))
        estimates[split] = {key: check_target(methods, key, panel, sources, streams[key][0],
                                              rows[key], choices, split == "reversed")
                            for key, (panel, sources) in targets.items()}
    aggregate = check_aggregate(results, estimates, streams)
    return dict(targets=len(targets), method_cells=len(methods), discovery_pairs=len(pairs),
                primary_choices=len(targets) * len(RULES), reversed_choices=len(targets) * len(RULES),
                primary_contrasts=len(targets) * len(CONTRASTS), reversed_contrasts=len(targets) * len(CONTRASTS),
                aggregate_rows=aggregate, summary_rows=check_summary(results, by_pool),
                bootstrap_check="interval bounds and weight sums only", tables=tables)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("discovery", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = verify(args.results, args.discovery)
    with args.output.open("x") as stream:
        print(json.dumps(report, indent=2), file=stream)
    print(report)
