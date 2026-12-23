"""Summarize paired CI and graph outcomes after reconstructing every successful search."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from statistics import mean

import numpy as np

from extension.check_discovery import require, verified_rows
from extension.discovery import PLAN


def write(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", newline="") as output:
        table = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        table.writeheader()
        for row in rows:
            table.writerow({k: round(v, 8) if isinstance(v, (float, np.floating)) else v
                            for k, v in row.items()})


def values(rows, field):
    return [r[field] for r in rows if r.get(field) is not None]


def average(rows, field):
    observed = values(rows, field)
    return mean(observed) if observed else None


def quantile(rows, field, prob):
    observed = values(rows, field)
    return float(np.quantile(observed, prob)) if observed else None


def cell(meta, rows):
    live = [r for r in rows if r["live_ok"]]
    warm = [r for r in live if r["rep"] % PLAN["block"]]
    first = [r for r in live if not r["rep"] % PLAN["block"]]
    peaks = [max(values(rows[i:i + PLAN["block"]], "peak_mib"))
             for i in range(0, len(rows), PLAN["block"])]
    summary = dict(meta, scheduled=len(rows), live_ok=len(live), fixed_ok=sum(r["fixed_ok"] for r in rows))
    for field in ("type_i", "power", "balanced", "adj_f1", "adj_precision", "adj_recall",
                  "shd", "collider_f1", "collider_precision", "collider_recall", "collider_fp",
                  "endpoint_f1", "arrow_f1", "exact_pag", "requests", "unique", "wrong"):
        summary[field] = average(rows, field)
    summary.update(first_wall_median_s=quantile(first, "wall_s", .5), warm_ok=len(warm),
                   warm_wall_median_s=quantile(warm, "wall_s", .5),
                   warm_wall_p95_s=quantile(warm, "wall_s", .95),
                   warm_cpu_median_s=quantile(warm, "cpu_s", .5), block_max_rss_mib=max(peaks))
    for metric in ("adj_precision", "collider_recall", "collider_precision", "collider_f1", "arrow_f1"):
        summary[metric + "_defined"] = len(values(live, metric))
    return summary


def by_order(meta, rows):
    for mode in ("fixed", "live"):
        for order in range(PLAN["max_order"] + 1):
            result = dict(meta, mode=mode, order=order)
            for truth, size, rate in [(True, "nulls", "null_rejection"),
                                      (False, "alternatives", "alt_rejection")]:
                key = mode, order, truth
                pairs = [r["rates"][key] for r in rows if key in r["rates"]]
                total = sum(p[0] for p in pairs)
                result[size] = total
                result[rate] = sum(p[1] for p in pairs) / total if total else None
            yield result


def propagation(meta, rows):
    out = dict(meta, live_ok=sum(r["live_ok"] for r in rows))
    out["no_error"] = sum(r.get("wrong") == 0 for r in rows)
    for kind in ("false_rejection", "miss"):
        out[kind] = sum(r.get("first_kind") == kind for r in rows)
    for order in range(3):
        out[f"first_order_{order}"] = sum(r.get("first_order") == order for r in rows)
    gains = values(rows, "first_shd_gain")
    out.update(replayed=len(gains), shd_improved=sum(x > 0 for x in gains),
               shd_unchanged=gains.count(0), shd_worse=sum(x < 0 for x in gains),
               mean_shd_reduction=average(rows, "first_shd_gain"),
               mean_collider_tp_change=average(rows, "first_collider_gain"),
               mean_endpoint_tp_change=average(rows, "first_endpoint_gain"))
    return out


def targeted(meta, rows):
    gains = values(rows, "target_replay_collider_gain")
    return dict(meta, scheduled=len(rows), fixed_target_ok=len(values(rows, "target_detected")),
                fixed_power=average(rows, "target_detected"), live_ok=len(values(rows, "deleted_12")),
                deleted_12=sum(values(rows, "deleted_12")), reached=sum(values(rows, "target_reached")),
                deleted_given_3=sum(bool(r.get("target_reached")) and not r["target_detected"]
                                    for r in rows),
                repairs=len(gains), newly_recovered=gains.count(1), recovered=sum(values(rows, "collider_tp")))


def bootstrap(rows):
    """Resample entire datasets within each frozen graph and parity, paired across methods."""
    seeds = np.array([r["seed"] for r in rows])
    rng = np.random.default_rng([PLAN["seed"], 14])
    draws = np.empty((PLAN["bootstrap"], len(rows)), dtype=int)
    for parity in (0, 1):
        for seed in sorted(set(seeds)):
            block = np.flatnonzero((np.arange(len(rows)) % 2 == parity) & (seeds == seed))
            draws[:, block] = rng.choice(block, (len(draws), len(block)), replace=True)
    return draws


def direction(x):
    return (x > 1e-12) * 1 - (x < -1e-12) * 1


def agreement(x, y):
    if direction(x) == 0 or direction(y) == 0:
        return "tie"
    return "agree" if direction(x) == direction(y) else "disagree"


def contrast(case, n, a, b, left, right, draws):
    result = dict(case=case, n=n, left=a, right=b)
    require([(r["rep"], r["seed"]) for r in left] == [(r["rep"], r["seed"]) for r in right],
            "unpaired comparison")
    for field in ("adj_f1", "balanced", "shd", "collider_recall", "endpoint_f1"):
        valid = [l.get(field) is not None and r.get(field) is not None for l, r in zip(left, right)]
        result[field + "_pairs"] = sum(valid)
        if not all(valid):
            continue
        diff = np.array([l[field] - r[field] for l, r in zip(left, right)])
        samples = diff[draws]
        lo, hi = np.quantile(samples.mean(axis=1), [.025, .975])
        result.update({field: float(diff.mean()), field + "_lo": lo, field + "_hi": hi})
    result["prediction"] = result["baseline"] = "incomplete"
    if "adj_f1" not in result or "balanced" not in result:
        return result
    def delta(field):
        return np.array([l[field] - r[field] for l, r in zip(left, right)])
    fixed, graph = delta("balanced"), delta("adj_f1")
    x, y, z = fixed[::2].mean(), graph[1::2].mean(), graph[::2].mean()
    result.update(even_balanced=x, odd_adj_f1=y, even_adj_f1=z, prediction=agreement(x, y),
                  baseline=agreement(z, y), fixed_tie=int(not direction(x)), outcome_tie=int(not direction(y)))
    for label, arr, side in [("even_balanced", fixed, 0), ("odd_adj_f1", graph, 1),
                             ("even_adj_f1", graph, 0)]:
        low, high = np.quantile(arr[draws[:, side::2]].mean(axis=1), [.025, .975])
        result[label + "_lo"], result[label + "_hi"] = low, high
    seeds = np.array([r["seed"] for r in left])
    if len(set(seeds)) > 1:
        keep = [seeds != s for s in sorted(set(seeds))]
        result["leave_one_dag_out_same_verdict"] = sum(
            agreement(fixed[k][::2].mean(), graph[k][1::2].mean()) == result["prediction"] for k in keep)
    return result


def summarize(directory, destination):
    receipt, grouped, errors = {}, defaultdict(list), Counter()
    for row in verified_rows(directory, receipt):
        grouped[row["case"], row["n"], row["method"]].append(row)
        for phase, error in row["errors"].items():
            errors[row["method"], phase, error] += 1
    tables = defaultdict(list)
    for case in PLAN["cases"]:
        name = case["id"]
        methods = PLAN["panels"][case["panel"]]
        for n in sorted(PLAN["n"]):
            for method in methods:
                meta = dict(case=name, n=n, method=method)
                rows = grouped[name, n, method]
                require([r["rep"] for r in rows] == list(range(PLAN["replicates"])), "replicates")
                tables["recovery"].append(cell(meta, rows))
                tables["by-order"].extend(by_order(meta, rows))
                tables["first-error"].append(propagation(meta, rows))
                if name == "mixed_sinks":
                    tables["mixed-sinks"].append(targeted(meta, rows))
                    transitions = Counter((r["original_separator"], r.get("replay_separator", ""))
                                          for r in rows if r["live_ok"])
                    for (before, after), count in sorted(transitions.items()):
                        tables["edge-paths"].append(dict(meta, original=before, after_repair=after, count=count))
            draws = bootstrap(grouped[name, n, methods[0]])
            for a, b in combinations(methods, 2):
                tables["paired"].append(contrast(name, n, a, b, grouped[name, n, a],
                                                grouped[name, n, b], draws))
        pairs = [row for row in tables["paired"] if row["case"] == name]
        entry = dict(case=name, pairs=len(pairs))
        for label in ("prediction", "baseline"):
            for result in ("agree", "disagree", "tie", "incomplete"):
                entry[f"{label}_{result}"] = sum(row[label] == result for row in pairs)
        shared = [r for r in pairs if all(r[k] in ("agree", "disagree") for k in ("prediction", "baseline"))]
        entry.update(both_decisive=len(shared), fixed_correct=sum(r["prediction"] == "agree" for r in shared),
                     graph_correct=sum(r["baseline"] == "agree" for r in shared))
        tables["prediction"].append(entry)
    receipt["errors"] = {"/".join(k): v for k, v in sorted(errors.items())}
    receipt["counts"] = {k: sum(r[k] for r in tables["recovery"])
                         for k in ("scheduled", "live_ok", "fixed_ok")}
    receipt["counts"]["first_replays"] = sum(r["replayed"] for r in tables["first-error"])
    receipt["counts"]["target_replays"] = sum(r["repairs"] for r in tables["mixed-sinks"])
    receipt["counts"]["unique_live_calls_completed_searches"] = sum(
        r["unique"] for rows in grouped.values() for r in rows if r["live_ok"])
    receipt["counts"]["requests_completed_searches"] = sum(
        r["requests"] for rows in grouped.values() for r in rows if r["live_ok"])
    destination.mkdir(parents=True, exist_ok=False)
    for name, rows in tables.items():
        write(destination / (name + ".csv"), rows)
    receipt["tables"] = {path.name: sha256(path.read_bytes()).hexdigest()
                         for path in sorted(destination.glob("*.csv"))}
    (destination / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    summarize(args.directory, args.destination)
