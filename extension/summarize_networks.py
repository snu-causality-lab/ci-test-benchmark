"""Validate and summarize paired external-network CI and PC-Stable trials."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

LIVE_STATUS = {"ok", "error", "query_budget", "wall_budget", "worker_exit", "not_scheduled"}
FIXED_STATUS = {"ok", "error", "wall_budget", "worker_exit"}
TYPED_DEFAULT = {
    "continuous": "fisher_z",
    "categorical": "g2_stratified_asymptotic",
    "mixed": "gfcm_author",
}
METRICS = ("adj_f1", "oracle_f1", "balanced", "search_success")
CONTRASTS = (
    ("fixed", "pilot"), ("fixed", "uniform"), ("pilot", "uniform"),
    ("fixed", "typed_default"), ("pilot", "typed_default"),
    ("fixed", "gfcm"), ("pilot", "gfcm"),
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def edges(items, nodes):
    result = {tuple(sorted(e)) for e in items}
    require(len(result) == len(items)
            and all(len(e) == 2 and 0 <= e[0] < e[1] < nodes for e in result),
            "duplicate or invalid undirected edges")
    return result


def graph_scores(observed, reference):
    tp = len(observed & reference)
    return (
        2 * tp / (len(observed) + len(reference)) if observed or reference else 1.0,
        tp / len(observed) if observed else None,
        tp / len(reference) if reference else None,
        len(observed ^ reference),
    )


def qkey(query):
    return query["i"], query["j"], tuple(query["z"]), query["is_null"]


def load_truth(plan, directory):
    designs = {}
    for case in plan["cases"]:
        name = case["id"]
        path = directory / (name + ".json")
        obj = json.loads(path.read_text())
        nodes = len(obj["names"])
        keys = [qkey(q) for q in obj["bank"]]
        require(obj["source"] == name and nodes == len(obj["types"])
                and len(set(obj["names"])) == nodes, f"invalid variable metadata for {name}")
        require(len({q[:3] for q in keys}) == len(keys) and {q[3] for q in keys} == {True, False},
                f"each bank needs distinct queries and both labels: {name}")
        for i, j, z, label in keys:
            require(isinstance(label, bool) and 0 <= i < j < nodes
                    and len(z) <= plan["max_order"] and tuple(sorted(set(z))) == z
                    and all(0 <= k < nodes and k not in (i, j) for k in z),
                    f"invalid query in {name}")
        local = obj["search_nodes"]
        require(len(set(local)) == len(local) and all(0 <= k < nodes for k in local),
                f"invalid ancestral search nodes: {name}")
        designs[name] = dict(
            keys=keys, nodes=len(local), graph=edges(obj["search_graph"], len(local)),
            oracle=edges(obj["search_oracle"], len(local)), oracle_queries=obj["search_oracle_queries"],
            oracle_kind=obj["oracle_kind"], sha256=digest(path),
        )
    return designs


def fixed_counts(queries, alpha):
    # Keep scheduled attempts, valid p-values, and rejections for both truth classes.
    counts = [0] * 6
    for q in queries:
        offset = 0 if q["is_null"] else 3
        counts[offset] += 1
        if q["status"] == "ok":
            counts[offset + 1] += 1
            counts[offset + 2] += q["p"] <= alpha
    return counts


def rates(counts):
    nulls, null_ok, false_positive, alts, alt_ok, true_positive = map(int, counts)
    return dict(
        null_queries=nulls, null_ok=null_ok, null_rejections=false_positive,
        alt_queries=alts, alt_ok=alt_ok, alt_rejections=true_positive,
        failure_rate=1 - (alt_ok + null_ok) / (alts + nulls),
        type_i_success=false_positive / null_ok if null_ok else None,
        type_i_missing_low=false_positive / nulls if nulls else None,
        type_i_missing_high=(false_positive + nulls - null_ok) / nulls if nulls else None,
        power_success=true_positive / alt_ok if alt_ok else None,
        power_missing_low=true_positive / alts if alts else None,
        power_missing_high=(true_positive + alts - alt_ok) / alts if alts else None,
        balanced=((null_ok - false_positive) / nulls + true_positive / alts) / 2
        if nulls and alts else None,
    )


def observation(row, design, alpha):
    live, fixed = row["live"], row["fixed"]
    qs = fixed["queries"]
    require(live["status"] in LIVE_STATUS, "unknown search status")
    for phase in (live, fixed):
        if phase.get("status") == "not_scheduled":
            continue
        for key in ("wall_s", "cpu_s", "peak_mib"):
            value = phase[key]
            if key != "wall_s" and value is None:
                continue
            require(isinstance(value, (int, float)) and math.isfinite(value) and value >= 0,
                    "invalid resource value")
    require([qkey(q) for q in qs] == design["keys"], "fixed query bank changed")
    for q in qs:
        require(q["status"] in FIXED_STATUS, "unknown fixed-query status")
        p = q.get("p")
        if q["status"] == "ok":
            require(isinstance(p, (int, float)) and 0 <= p <= 1, "invalid p-value")
        else:
            require(p is None, "failed query with a p-value")
    ok = live["status"] == "ok"
    has_search = live["status"] != "not_scheduled"
    f1 = oracle_f1 = 0.0 if has_search else None
    precision = recall = shd = oracle_shd = None
    if ok:
        observed = edges(live["edges"], design["nodes"])
        f1, precision, recall, shd = graph_scores(observed, design["graph"])
        oracle_f1, _, _, oracle_shd = graph_scores(observed, design["oracle"])
    counts = fixed_counts(qs, alpha)
    return dict(
        adj_f1=f1, oracle_f1=oracle_f1, adj_shd=shd, oracle_shd=oracle_shd,
        precision=precision, recall=recall, search_success=ok, search_scheduled=has_search,
        exact_graph=ok and shd == 0, exact_oracle=ok and oracle_shd == 0,
        requests=live.get("requests"), counts=counts, **rates(counts),
    )


def check_raw(plan, plan_hash, directory, designs, *, keep_fixed_p=False):
    from extension.networks import schedule

    shards = sorted(directory.glob("*.jsonl"))
    expected = schedule(plan)
    require(len(shards) == len(expected),
            f"incomplete run: {len(shards)} shards for {len(expected)} blocks")
    groups = defaultdict(list)
    strata = defaultdict(lambda: np.zeros(6, dtype=int))
    errors = Counter()
    data = {}
    schemas = {}
    source_hash = None
    shard_hash = sha256()
    for index, (path, task) in enumerate(zip(shards, expected)):
        case, n, method, start = task
        name = case["id"]
        design = designs[name]
        reps = list(range(start, min(start + plan["block"], plan["replicates"])))
        require(int(path.stem) == index, f"missing or misnamed shard: {index}")
        shard_hash.update(bytes.fromhex(digest(path)))
        found = []
        with path.open() as stream:
            header = json.loads(next(stream))
            wanted = dict(index=index, case=name, n=n, method=method, start=start,
                          truth_sha256=design["sha256"], plan_sha256=plan_hash)
            require(all(header[k] == v for k, v in wanted.items()), f"wrong shard header: {path.name}")
            source_hash = source_hash or header["source_sha256"]
            require(source_hash == header["source_sha256"], "mixed runner versions")
            schema_hash = header["schema_sha256"]
            require(schemas.setdefault(name, schema_hash) == schema_hash, "mixed data schemas")
            for line in stream:
                row = json.loads(line)
                rep = row["rep"]
                require((row["case"], row["n"], row["method"]) == (name, n, method)
                        and rep in reps, "misplaced trial")
                found.append(rep)
                dataset = name, n, rep
                value = row["data_sha256"]
                require(isinstance(value, str) and len(value) == 64
                        and all(c in "0123456789abcdef" for c in value), "invalid dataset digest")
                require(value == data.setdefault(dataset, value), f"unpaired dataset: {dataset}")
                stats = observation(row, design, plan["alpha"])
                if keep_fixed_p:
                    stats["null_p"] = [q.get("p") for q in row["fixed"]["queries"] if q["is_null"]]
                    stats["alt_p"] = [q.get("p") for q in row["fixed"]["queries"] if not q["is_null"]]
                eligible = (n in plan.get("search_n", plan["n"])
                            and rep < plan.get("search_replicates", plan["replicates"]))
                require(stats["search_scheduled"] == eligible, "unexpected search scheduling")
                for phase, items in (("search", [row["live"]]), ("fixed", row["fixed"]["queries"])):
                    for item in items:
                        if item["status"] not in {"ok", "not_scheduled"}:
                            errors[name, n, method, phase, item["status"], item.get("error", "")] += 1
                for q in row["fixed"]["queries"]:
                    for axis, level in (("order", len(q["z"])),
                                        ("constant_endpoint", bool(q["constant_endpoint"])),
                                        ("constant_z", bool(q["constant_z"])),
                                        ("absent_levels", bool(q["absent_levels"]))):
                        strata[name, n, method, axis, level] += fixed_counts([q], plan["alpha"])
                for phase, raw in (("search", row["live"]), ("fixed", row["fixed"])):
                    for field in ("wall_s", "cpu_s", "peak_mib", "warm"):
                        stats[f"{phase}_{field}"] = raw.get(field)
                stats.update(rep=rep, search_status=row["live"]["status"],
                             constant_dataset=bool(row["constant_columns"]),
                             absent_dataset=bool(row["absent_levels"]))
                groups[name, n, method].append(stats)
        require(found == reps, f"missing, repeated or unordered trials: {path.name}")
    require(len(set(data.values())) == len(data), "reused dataset across scheduled draws")
    receipt = dict(blocks=len(shards), trials=sum(map(len, groups.values())), datasets=len(data),
                   source_sha256=source_hash, schema_sha256=schemas,
                   ordered_shard_digests_sha256=shard_hash.hexdigest())
    return groups, strata, errors, receipt


def quantile(values, p):
    return float(np.quantile(values, p)) if len(values) else None


def sample_indices(plan, case_id, n, parity, count):
    rng = np.random.default_rng([plan["seed"], 66, case_id, n, 2 if parity is None else parity])
    return rng.integers(0, count, size=(plan.get("bootstrap", 2000), count))


def intervals(row, name, samples):
    row[name + "_lo"] = quantile(samples, .025)
    row[name + "_hi"] = quantile(samples, .975)


def empirical_means(values, indices):
    return np.vstack([values.mean(axis=0), values[indices].mean(axis=1)])


def mean_field(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return float(np.mean(values)) if values else None


def describe_cell(meta, rows, plan, case_id):
    searches = [r for r in rows if r["search_scheduled"]]
    successes = [r for r in searches if r["search_success"]]
    counts = np.asarray([r["counts"] for r in rows], dtype=int)
    outcome = dict(meta, scheduled=len(rows), scheduled_search=len(searches),
                   completed_search=len(successes),
                   fixed_complete=sum(r["failure_rate"] == 0 for r in rows),
                   **rates(counts.sum(axis=0)))
    for status in sorted(LIVE_STATUS - {"ok", "not_scheduled"}):
        outcome["search_" + status] = sum(r["search_status"] == status for r in searches)
    for field in ("constant_dataset", "absent_dataset"):
        outcome[field + "s"] = sum(r[field] for r in rows)
    idx = sample_indices(plan, case_id, meta["n"], None, len(rows))
    boot_counts = counts[idx].sum(axis=1)
    for metric, numerator, denominator in (("type_i", 2, 1), ("power", 5, 4)):
        defined = boot_counts[:, denominator] > 0
        intervals(outcome, metric + "_success",
                  boot_counts[defined, numerator] / boot_counts[defined, denominator])
    for pool, fields in (
        (rows, ("balanced", "failure_rate")),
        (searches, ("adj_f1", "oracle_f1", "search_success", "exact_graph", "exact_oracle")),
    ):
        if not pool:
            continue
        samples = idx if pool is rows else sample_indices(plan, case_id, meta["n"], None, len(pool))
        for field in fields:
            values = np.array([r[field] for r in pool], dtype=float)
            outcome[field] = float(values.mean())
            intervals(outcome, field, values[samples].mean(axis=1))
    for field in ("adj_f1", "oracle_f1", "adj_shd", "oracle_shd", "precision", "recall"):
        outcome[field + "_success"] = mean_field(successes, field)
    outcome["requests_attempted_mean"] = mean_field(searches, "requests")
    for phase, all_rows in (("search", searches), ("fixed", rows)):
        warm = [r for r in all_rows if r[f"{phase}_warm"]]
        complete = [r for r in warm if
                    (r["search_success"] if phase == "search" else r["failure_rate"] == 0)]
        outcome[f"{phase}_warm_complete"] = len(complete)
        outcome[f"{phase}_warm_attempted"] = len(warm)
        for label, field, p in (("wall_p50", "wall_s", .5), ("wall_p95", "wall_s", .95),
                                ("cpu_p50", "cpu_s", .5)):
            outcome[f"{phase}_warm_{label}_s"] = quantile(
                [r[f"{phase}_{field}"] for r in complete if r[f"{phase}_{field}"] is not None], p)
        outcome[f"{phase}_warm_attempt_wall_p50_s"] = quantile([r[f"{phase}_wall_s"] for r in warm], .5)
        outcome[f"{phase}_max_rss_mib"] = max(
            (r[f"{phase}_peak_mib"] for r in all_rows if r[f"{phase}_peak_mib"] is not None), default=None)
    return outcome


def winner_weights(scores):
    winners = scores.max(axis=1, keepdims=True) - scores <= 1e-12
    return winners / winners.sum(axis=1, keepdims=True)


def fixed_weights(methods, panel, dimensions):
    require(methods and len(set(methods)) == len(methods) and all(m in panel for m in methods),
            "invalid selection")
    weights = np.zeros(dimensions)
    for name in methods:
        weights[:, panel.index(name)] = 1 / len(methods)
    return weights


def prepare_development(plan, plan_hash, path):
    obj = json.loads(path.read_text())
    require(obj["plan_sha256"] == plan_hash, "locked development choices refer to a different plan")
    for read_key, expect_key in (("source_methods_sha256", "dev_methods_sha256"),
                                 ("source_groups_sha256", "dev_group_sha256")):
        require(obj[read_key] == plan[expect_key], "inconsistent development provenance")
    expected = {(panel, n, rule) for panel in plan["panels"] for n in plan["n"]
                for rule in ("fixed", "pilot")}
    result = {(r["panel"], r["n"], r["rule"]): r["winners"] for r in obj["choices"]}
    require(set(result) == expected and len(result) == len(obj["choices"]),
            "incomplete or repeated development choices")
    return result


def bootstrap_scores(plan, case_id, n, by_method, parity):
    selected = [rows if parity is None else rows[parity::2] for rows in by_method]
    scores = {}
    for field in METRICS:
        selection = selected if field == "balanced" else [
            [r for r in rows if r["search_scheduled"]] for rows in selected]
        count = len(selection[0])
        if count:
            idx = sample_indices(plan, case_id, n, parity, count)
            values = np.array([[r[field] for r in rows] for rows in selection], dtype=float).T
            scores[field] = empirical_means(values, idx)
    return scores


def record_choices(tables, meta, weights, target, panel, pool):
    for rule, w in weights.items():
        row = dict(meta, rule=rule,
                   methods="|".join(m for m, x in zip(panel, w[0]) if x > 0))
        for metric, values in target.items():
            row[metric] = float(w[0] @ values[0])
            if rule != "hindsight":
                intervals(row, metric, values[1:] @ w[0])
        row["regret"] = float(max(target["adj_f1"][0]) - row["adj_f1"])
        tables["choices"].append(row)
        if rule in {"fixed", "pilot"}:
            for method, weight, boot in zip(panel, w[0], w[1:].mean(axis=0)):
                tables["selection_weights"].append(dict(meta, rule=rule, method=method,
                                                       weight=weight, bootstrap_weight=boot))
    for a, b in CONTRASTS:
        if a not in weights or b not in weights:
            continue
        name = f"{a}_minus_{b}"
        diff = weights[a] - weights[b]
        f1 = target["adj_f1"]
        conditional = f1 @ diff[0]
        reselected = np.sum(f1 * diff, axis=1)
        row = dict(meta, contrast=name, adj_f1=conditional[0])
        intervals(row, "adj_f1", conditional[1:])
        if meta["split"] != "development":
            intervals(row, "adj_f1_reselect", reselected[1:])
        tables["transfer"].append(row)
        for key in (meta["panel"], "all"):
            pool[key, name].append((conditional, reselected))


def transfer(plan, splits, tables, development):
    """Compare locked and leave-one-network-out choice on their eligible targets."""
    by_panel = defaultdict(list)
    for case in plan["cases"]:
        by_panel[case["panel"]].append(case["id"])
    require(all(len(names) >= 2 for names in by_panel.values()), "need peers within each panel")
    designs = [("even_to_odd", 0), ("odd_to_even", 1)]
    if development is not None:
        designs.append(("development", None))
    for split, train in designs:
        pool = defaultdict(list)
        for panel_name, names in by_panel.items():
            panel = plan["panels"][panel_name]
            for name in names:
                peers = [other for other in names if other != name]
                for n in plan["n"]:
                    target = splits[name, n, None if train is None else 1 - train]
                    if "adj_f1" not in target:
                        continue
                    dimensions = target["adj_f1"].shape
                    weights = {"uniform": np.full(dimensions, 1 / len(panel)),
                               "hindsight": winner_weights(target["adj_f1"])}
                    for rule, field in (("fixed", "balanced"), ("pilot", "adj_f1")):
                        if train is None:
                            weights[rule] = fixed_weights(development[panel_name, n, rule], panel, dimensions)
                        else:
                            train_scores = np.mean([splits[peer, n, train][field] for peer in peers], axis=0)
                            weights[rule] = winner_weights(train_scores)
                    for rule, method in (("typed_default", TYPED_DEFAULT[panel_name]),
                                         ("gfcm", "gfcm_author")):
                        if method in panel:
                            weights[rule] = fixed_weights([method], panel, dimensions)
                    meta = dict(split=split, case=name, n=n, panel=panel_name,
                                peers="|".join(peers) if train is not None else "development generators")
                    record_choices(tables, meta, weights, target, panel, pool)
        for (group, contrast), series in pool.items():
            conditional, reselected = np.mean(series, axis=0)
            observed = np.array([fixed[0] for fixed, _ in series])
            row = dict(split=split, pool=group, contrast=contrast, cells=len(series),
                       adj_f1=conditional[0], higher=sum(observed > 1e-12),
                       tied=sum(abs(observed) <= 1e-12), lower=sum(observed < -1e-12))
            intervals(row, "adj_f1", conditional[1:])
            if train is not None:
                intervals(row, "adj_f1_reselect", reselected[1:])
            tables["transfer_overview"].append(row)


def summarize(plan_path, truth, raw, dest, development_path=None):
    require(not dest.exists(), "use a fresh output directory")
    plan_hash = digest(plan_path)
    plan = json.loads(plan_path.read_text())
    require(plan["replicates"] >= 4 and plan["replicates"] % 2 == 0,
            "need two equal halves with at least two replicates each")
    require(plan.get("search_replicates", plan["replicates"]) >= 4
            and plan.get("bootstrap", 2000) > 0, "inadequate resample or search schedule")
    development = prepare_development(plan, plan_hash, development_path) if development_path else None
    designs = load_truth(plan, truth)
    groups, strata, errors, receipt = check_raw(plan, plan_hash, raw, designs)
    tables = defaultdict(list)
    splits = {}
    for case_id, case in enumerate(plan["cases"]):
        name, panel_name = case["id"], case["panel"]
        panel = plan["panels"][panel_name]
        design = designs[name]
        f1, precision, recall, shd = graph_scores(design["oracle"], design["graph"])
        tables["oracle"].append(dict(case=name, panel=panel_name, nodes=design["nodes"],
                                     graph_edges=len(design["graph"]), oracle_edges=len(design["oracle"]),
                                     adj_f1=f1, precision=precision, recall=recall, shd=shd,
                                     oracle_kind=design["oracle_kind"], oracle_queries=design["oracle_queries"]))
        for n in plan["n"]:
            meta = dict(case=name, panel=panel_name, n=n)
            by_method = [groups[name, n, method] for method in panel]
            for method, rows in zip(panel, by_method):
                tables["methods"].append(describe_cell(dict(meta, method=method), rows, plan, case_id))
            for parity in (None, 0, 1):
                splits[name, n, parity] = bootstrap_scores(plan, case_id, n, by_method, parity)
            for ref in dict.fromkeys([TYPED_DEFAULT[panel_name], "gfcm_author"]):
                if ref not in panel:
                    continue
                means = splits[name, n, None]
                ref_id = panel.index(ref)
                for method_id, method in enumerate(panel):
                    if method == ref:
                        continue
                    row = dict(meta, method=method, reference=ref)
                    for metric, x in means.items():
                        delta = x[:, method_id] - x[:, ref_id]
                        row[metric] = float(delta[0])
                        intervals(row, metric, delta[1:])
                    tables["paired"].append(row)
    for (case, n, method, field, value), counts in sorted(strata.items()):
        tables["strata"].append(dict(case=case, n=n, method=method, stratum=field,
                                     value=value, **rates(counts)))
    for (case, n, method, phase, status, message), count in sorted(errors.items()):
        tables["failures"].append(dict(case=case, n=n, method=method, phase=phase, status=status,
                                       error=message, count=count))
    transfer(plan, splits, tables, development)
    dest.mkdir(parents=True)
    for name, rows in tables.items():
        header = list(dict.fromkeys(key for row in rows for key in row))
        with (dest / (name + ".csv")).open("x", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=header, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    receipt.update(plan_sha256=plan_hash, summary_code_sha256=digest(Path(__file__)),
                   development_sha256=digest(development_path) if development_path else None,
                   truth_hashes={name: d["sha256"] for name, d in designs.items()},
                   tables={p.name: digest(p) for p in sorted(dest.glob("*.csv"))},
                   scheduled_searches=sum(r["scheduled_search"] for r in tables["methods"]),
                   completed_searches=sum(r["completed_search"] for r in tables["methods"]),
                   scheduled_fixed_queries=sum(r["null_queries"] + r["alt_queries"] for r in tables["methods"]),
                   completed_fixed_queries=sum(r["null_ok"] + r["alt_ok"] for r in tables["methods"]))
    (dest / "summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("plan", "truth", "raw", "destination"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("--development", type=Path)
    args = parser.parse_args()
    summarize(args.plan, args.truth, args.raw, args.destination, args.development)
