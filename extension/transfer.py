"""Choose CI tests across discovery generators using archived decisions only."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension.check_discovery import require, verified_rows
from extension.discovery import PLAN, ROOT

MANIFEST = ROOT / "suites/transfer.json"
DESIGN = json.loads(MANIFEST.read_text())
CONTRASTS = {
    "fixed_minus_pilot": ("fixed", "pilot"),
    "fixed_minus_uniform": ("fixed", "uniform"),
    "pilot_minus_uniform": ("pilot", "uniform"),
    "fixed_minus_local": ("fixed", "local_fixed"),
    "pilot_minus_local": ("pilot", "local_pilot"),
    "fixed_minus_reference": ("fixed", "reference"),
    "pilot_minus_reference": ("pilot", "reference"),
}
METRICS = ("balanced", "adj_f1", "type_i", "power", "shd", "unique")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def partitions(design, plan):
    """Each opposing stream supplies all its views, or the split is invalid."""
    cases = {c["id"]: c for c in plan["cases"]}
    result = {}
    for group, blocks in design["groups"].items():
        require(len(blocks) == 2 and all(blocks), "two nonempty sources required")
        for side, views in enumerate(blocks):
            sources = blocks[1 - side]
            for name in views:
                case = cases[name]
                label = ("FCI" if case.get("fci") else "PC") + "-" + case["panel"]
                require(group == label and name not in result, "wrong group or repeated target")
                require(all(cases[v]["stream"] == case["stream"] for v in views)
                        and all(cases[v]["stream"] != case["stream"] for v in sources),
                        "overlapping or fragmented stream")
                result[name] = (group, sources, len(views))
    require(result.keys() == cases.keys(), "missing target")
    return result


def sample_indices(seeds, stream, n, parity, count):
    """Shared draws for views of the same observations, stratified by graph."""
    idx = np.empty((count, len(seeds)), dtype=int)
    for seed in np.unique(seeds):
        block = np.flatnonzero(seeds == seed)
        rng = np.random.default_rng([DESIGN["bootstrap_seed"], stream, n, parity, int(seed)])
        idx[:, block] = rng.choice(block, size=(count, len(block)))
    return idx


def check_rows(columns):
    expected = list(range(PLAN["replicates"]))
    for rows in columns:
        require([r["rep"] for r in rows] == expected, "missing or misordered trials")
        require(all(a["seed"] == b["seed"] for a, b in zip(rows, columns[0])), "unpaired DAG")
        require(all(r["fixed_ok"] and r["live_ok"] for r in rows),
                "incomplete archive, cannot silently change candidate sets")


def split_data(columns, case, n, parity):
    """Return half-sample means. Row zero is observed, remaining rows are resamples."""
    half = [rows[parity::2] for rows in columns]
    seeds = np.array([r["seed"] for r in half[0]])
    idx = sample_indices(seeds, case["stream"], n, parity, DESIGN["resamples"])
    means, extras = {}, {}
    metrics = METRICS + (("endpoint_f1", "exact_pag") if case.get("fci") else ())
    if all(r["collider_recall"] is not None for rows in half for r in rows):
        metrics += ("collider_recall",)
    for key in metrics:
        x = np.array([[r[key] for r in rows] for rows in half], dtype=float).T
        require(np.isfinite(x).all(), f"undefined {key}")
        if key in ("balanced", "adj_f1", "type_i", "power"):
            means[key] = np.vstack([x.mean(0), x[idx].mean(1)])
        else:
            extras[key] = x.mean(0)
    for field in ("wall_s", "cpu_s"):
        extras["warm_" + field] = np.array([
            np.mean([r[field] for r in rows if r["rep"] % PLAN["block"]]) for rows in half])
    extras["peak_mib"] = np.array([max(r["peak_mib"] for r in rows) for rows in half])
    for field in ("fixed_ok", "live_ok"):
        extras[field] = np.array([sum(r[field] for r in rows) for rows in half])
    return means, {**extras, **{k: x[0] for k, x in means.items()}}


def winner_weights(scores):
    require(np.isfinite(scores).all(), "nonfinite ranking")
    tied = scores.max(1, keepdims=True) - scores <= DESIGN["tie_tolerance"]
    return tied / tied.sum(1, keepdims=True)


def policies(source, local, target):
    """Only the hindsight comparator reads evaluation scores to choose a test."""
    fixed = np.mean([s["balanced"] for s in source], axis=0)
    pilot = np.mean([s["adj_f1"] for s in source], axis=0)
    return dict(fixed=winner_weights(fixed), pilot=winner_weights(pilot),
                local_fixed=winner_weights(local["balanced"]),
                local_pilot=winner_weights(local["adj_f1"]),
                uniform=np.full(fixed.shape, 1 / fixed.shape[1]),
                oracle=winner_weights(target["adj_f1"]))


def expected(weights, scores):
    return (weights * scores).sum(axis=1)


def evaluate(weights, scores):
    return expected(weights[:1], scores), expected(weights, scores)


def interval(samples):
    return np.quantile(samples[1:], [.025, .975])


def summarize_contrasts(series):
    row = {}
    for key, (conditional, reselected) in series.items():
        row[key] = conditional[0]
        row[key + "_lo"], row[key + "_hi"] = interval(conditional)
        row[key + "_reselect_lo"], row[key + "_reselect_hi"] = interval(reselected)
    return row


def compare(weights, scores, panel):
    estimates = {r: evaluate(w, scores) for r, w in weights.items()}
    reference = scores[:, panel.index(DESIGN["fixed_reference"])]
    estimates["reference"] = (reference, reference)
    return {k: np.subtract(estimates[a], estimates[b]) for k, (a, b) in CONTRASTS.items()}


def labels(weights, panel):
    return "|".join(m for m, w in zip(panel, weights[0]) if w > 0)


def choice(meta, rule, weights, panel, target, means):
    w = weights[0]
    sources = meta["sources"] if rule in ("fixed", "pilot") else (
        "" if rule == "uniform" else meta["case"])
    row = dict(meta, rule=rule, winners=labels(weights, panel), sources=sources,
               tied=len(np.flatnonzero(w)) > 1 and rule != "uniform")
    for key, values in means.items():
        if key == "peak_mib":
            row[key] = max(values[w > 0])
        elif key.endswith("_ok"):
            row[key] = min(values[w > 0])
        else:
            row[key] = w @ values
    # Hindsight is selected on the very outcomes it is evaluated on.
    row["regret"] = max(0., max(means["adj_f1"]) - row["adj_f1"])
    if rule != "oracle":
        for key in ("adj_f1", "type_i", "power"):
            row[key + "_lo"], row[key + "_hi"] = interval(expected(weights[:1], target[key]))
    return row


def write_csv(path, records):
    names = list(dict.fromkeys(k for row in records for k in row))
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def overview(records):
    """Descriptive macro means within the named set of target cells."""
    grouped = defaultdict(list)
    for row in records:
        for pool in ("all_cases", row["group"], f"n={row['n']}"):
            grouped[pool, row["rule"]].append(row)
    for (pool, rule), rows in grouped.items():
        out = dict(pool=pool, rule=rule, cells=len(rows), ties=sum(r["tied"] for r in rows))
        for metric in ("adj_f1", "regret", "type_i", "power", "shd", "warm_wall_s",
                       "warm_cpu_s", "unique", "endpoint_f1", "exact_pag", "collider_recall"):
            if all(metric in r for r in rows):
                out[metric] = np.mean([r[metric] for r in rows])
        out["max_peak_mib"] = max(r["peak_mib"] for r in rows)
        out["max_regret"] = max(r["regret"] for r in rows)
        out["max_type_i"] = max(r["type_i"] for r in rows)
        yield out


def summarize(groups, splits, parity, tables):
    """Compute each target separately, retaining replicate alignment for pooled means."""
    results = []
    primary = parity == DESIGN["primary_training_parity"]
    name = "comparisons" if primary else "reversed"
    for (case, n), halves in splits.items():
        group, sources, views = groups[case]
        panel = PLAN["panels"][group.split("-")[1]]
        local = halves[parity][0]
        target, means = halves[1 - parity]
        source = [splits[s, n][parity][0] for s in sources]
        weights = policies(source, local, target)
        delta = compare(weights, target["adj_f1"], panel)
        meta = dict(case=case, n=n, group=group, sources="|".join(sources))
        row = dict(meta, **{k: labels(weights[k], panel) for k in ("fixed", "pilot")})
        tables[name].append(dict(row, **summarize_contrasts(delta)))
        results.append((group, views, delta))
        for rule, w in weights.items():
            tables["choices" if primary else "reversed_choices"].append(
                choice(meta, rule, w, panel, target, means))
        if not primary:
            continue
        for i, method in enumerate(panel):
            values = {prefix + "_" + k: v[i] for prefix, (_, half) in zip(("even", "odd"), halves)
                      for k, v in half.items()}
            for rule, metric in (("fixed", "balanced"), ("pilot", "adj_f1")):
                values[rule + "_source_score"] = np.mean([s[metric][0, i] for s in source])
                values[rule + "_weight"] = weights[rule][0, i]
                values[rule + "_bootstrap_weight"] = weights[rule][1:, i].mean()
            tables["methods"].append(dict(meta, method=method, **values))

    for pool in ("all_cases", "equal_streams", *DESIGN["groups"]):
        cells = [(views, d) for g, views, d in results if pool in ("all_cases", "equal_streams", g)]
        mass = [1 / views if pool == "equal_streams" else 1 for views, _ in cells]
        for key in CONTRASTS:
            vectors = [d[key] for _, d in cells]
            conditional, reselected = np.average(vectors, weights=mass, axis=0)
            lo, hi = interval(conditional)
            low, high = interval(reselected)
            points = np.array([v[0, 0] for v in vectors])
            tol = DESIGN["tie_tolerance"]
            tables["aggregate"].append(dict(split=name, pool=pool, contrast=key, cells=len(cells),
                mean=conditional[0], lo=lo, hi=hi, reselect_lo=low, reselect_hi=high,
                positive=sum(points > tol), tied=sum(abs(points) <= tol), negative=sum(points < -tol)))


def analyze(directory, destination, reference):
    require(not destination.exists(), "use a new output directory")
    groups = partitions(DESIGN, PLAN)
    require((DESIGN["primary_training_parity"], DESIGN["reverse_training_parity"]) == (0, 1),
            "archive requires even training and odd evaluation")
    receipt_file = reference / "verification.json"
    archived = ROOT / "results/discovery/verification.json"
    require(digest(archived) == DESIGN["discovery_receipt_sha256"], "changed archive receipt")
    expected_receipt = json.loads(receipt_file.read_text())
    receipt, trials = {}, defaultdict(list)
    for row in verified_rows(directory, receipt):
        trials[row["case"], row["n"], row["method"]].append(row)
    for field in ("blocks", "datasets", "source_sha256", "manifest_sha256",
                  "ordered_block_digests_sha256", "runtime_blocks", "graph_instances",
                  "independently_checked_labels"):
        require(receipt[field] == expected_receipt[field], f"wrong discovery input {field}")
    require(not expected_receipt["errors"], "input contains failed calls")
    total = sum(map(len, trials.values()))
    require(total == expected_receipt["counts"]["scheduled"] == 10560, "incomplete schedule")

    splits, tables = {}, defaultdict(list)
    for case in PLAN["cases"]:
        panel = PLAN["panels"][case["panel"]]
        for n in sorted(PLAN["n"]):
            columns = [trials[case["id"], n, m] for m in panel]
            check_rows(columns)
            splits[case["id"], n] = [split_data(columns, case, n, p) for p in (0, 1)]
    for parity in (DESIGN["primary_training_parity"], DESIGN["reverse_training_parity"]):
        summarize(groups, splits, parity, tables)
    for label in ("choices", "reversed_choices"):
        tables["summary"].extend(dict(split=label, **r) for r in overview(tables[label]))

    n_choices = len(PLAN["n"]) * sum(len(blocks) for blocks in DESIGN["groups"].values())
    receipt.update(discovery_receipt_sha256=digest(receipt_file),
                   archived_input=digest(receipt_file) == DESIGN["discovery_receipt_sha256"],
                   transfer_sha256=digest(MANIFEST), resamples=DESIGN["resamples"],
                   scheduled=total, targets=len(splits), source_choices=n_choices,
                   code={f: digest(ROOT / "extension" / f)
                         for f in ("transfer.py", "check_discovery.py", "check_transfer.py", "plot_transfer.py")})
    destination.mkdir(parents=True)
    for name, rows in tables.items():
        write_csv(destination / (name + ".csv"), rows)
    receipt["tables"] = {p.name: digest(p) for p in sorted(destination.glob("*.csv"))}
    (destination / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="raw discovery JSONL directory")
    parser.add_argument("destination", type=Path)
    parser.add_argument("--reference", type=Path, default=ROOT / "results/discovery",
                        help="summaries from the same run, including verification.json")
    args = parser.parse_args()
    analyze(args.directory, args.destination, args.reference)
