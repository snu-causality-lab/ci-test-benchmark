"""Recompute external-network point estimates directly from archived trials."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from math import floor, isclose, isfinite
from pathlib import Path
from statistics import mean


DEFAULT = {"continuous": "fisher_z", "categorical": "g2_stratified_asymptotic",
           "mixed": "gfcm_author"}
CONTRASTS = (("fixed", "pilot"), ("fixed", "uniform"), ("pilot", "uniform"),
             ("fixed", "typed_default"), ("pilot", "typed_default"),
             ("fixed", "gfcm"), ("pilot", "gfcm"))
METRICS = ("adj_f1", "oracle_f1", "balanced", "search_success")
FAIL_SEARCH = {"error", "wall_budget", "query_budget", "worker_exit"}
FAIL_FIXED = FAIL_SEARCH - {"query_budget"}
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def equivalent(expected, actual):
    if expected is None:
        return actual in ("", None)
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return actual not in ("", None) and isclose(float(actual), expected, abs_tol=1e-12, rel_tol=0)
    return actual == str(expected)


class Tables:
    """Consume each expected CSV row once and compare independently derived fields."""
    def __init__(self, folder):
        self.folder = folder
        self.remaining = {}
        self.checked = Counter()

    def row(self, name, keys, **fields):
        if name not in self.remaining:
            key_columns = tuple(keys)
            data = {}
            for r in read_csv(self.folder / (name + ".csv")):
                k = tuple(r[f] for f in key_columns)
                require(k not in data, f"{name}: duplicate seed row {k}")
                data[k] = r
                for column, low in r.items():
                    if column.endswith("_lo") and low:
                        high = r[column[:-3] + "_hi"]
                        require(high and -1 - 1e-12 <= float(low) <= float(high) <= 1 + 1e-12,
                                f"{name}: invalid interval at {k}: {column}")
            self.remaining[name] = data
        key = tuple(str(v) for v in keys.values())
        data = self.remaining[name]
        require(key in data, f"{name}: missing row {key}")
        row = data.pop(key)
        for field, expected in fields.items():
            require(field in row or expected is None, f"{name}: missing field {field}")
            require(equivalent(expected, row.get(field)),
                    f"{name} {key}: {field} {row.get(field)!r} differs from expected {expected!r}")
        self.checked[name] += 1


def winners(scores):
    best = max(scores.values())
    return [method for method, score in scores.items() if best - score <= 1e-12]


def locked_choices(path, plan, plan_hash):
    if path is None:
        return {}
    design = read_json(path)
    tables_path, streams_path = (ROOT / "results/transfer/methods.csv", ROOT / "suites/transfer.json")
    for source, lock, plan_key in (
        (tables_path, "source_methods_sha256", "dev_methods_sha256"),
        (streams_path, "source_groups_sha256", "dev_group_sha256"),
    ):
        require(digest(source) == plan[plan_key] == design[lock], f"wrong development source: {source}")
    require(design["plan_sha256"] == plan_hash, "wrong plan in locked choices")
    scores = {(r["case"], int(r["n"]), r["method"]): r for r in read_csv(tables_path)}
    groups = read_json(streams_path)["groups"]
    selected = {}
    for row in design["choices"]:
        panel, n, rule = row["panel"], row["n"], row["rule"]
        key = panel, n, rule
        require(key not in selected, f"repeated development key: {key}")
        metric = {"fixed": "even_balanced", "pilot": "even_adj_f1"}[rule]
        calc = {method: mean(mean(float(scores[case, n, method][metric]) for case in stream)
                             for stream in groups["PC-" + panel]) for method in plan["panels"][panel]}
        require(set(calc) == set(row["scores"]) and
                all(equivalent(v, row["scores"][k]) for k, v in calc.items()),
                f"development score mismatch: {key}")
        require(winners(calc) == row["winners"], f"development winner mismatch: {key}")
        selected[key] = row["winners"]
    require(set(selected) == {(p, n, r) for p in plan["panels"] for n in plan["n"]
                              for r in ("fixed", "pilot")}, "incomplete development choices")
    return selected


def edge_set(sequence, width):
    canonical = {frozenset(edge) for edge in sequence}
    require(len(canonical) == len(sequence)
            and all(len(edge) == 2 and all(type(i) is int and 0 <= i < width for i in edge)
                    for edge in canonical), "invalid skeleton")
    return canonical


def scores(graph, reference):
    tp = len(graph & reference)
    fp, fn = len(graph) - tp, len(reference) - tp
    return dict(f1=(2 * tp / (2 * tp + fp + fn) if tp or fp or fn else 1),
                precision=(tp / len(graph) if graph else None),
                recall=(tp / len(reference) if reference else None), shd=fp + fn)


def fixed_rates(c):
    null, alt = True, False
    scheduled = lambda label: c[label, "ok"] + c[label, "failed"]
    ratio = lambda a, b: a / b if b else None
    correct = c[null, "ok"] - c[null, "reject"]
    return dict(
        null_queries=scheduled(null), null_ok=c[null, "ok"], null_rejections=c[null, "reject"],
        alt_queries=scheduled(alt), alt_ok=c[alt, "ok"], alt_rejections=c[alt, "reject"],
        failure_rate=(c[null, "failed"] + c[alt, "failed"]) / (scheduled(null) + scheduled(alt)),
        type_i_success=ratio(c[null, "reject"], c[null, "ok"]),
        type_i_missing_low=ratio(c[null, "reject"], scheduled(null)),
        type_i_missing_high=ratio(c[null, "reject"] + c[null, "failed"], scheduled(null)),
        power_success=ratio(c[alt, "reject"], c[alt, "ok"]),
        power_missing_low=ratio(c[alt, "reject"], scheduled(alt)),
        power_missing_high=ratio(c[alt, "reject"] + c[alt, "failed"], scheduled(alt)),
        balanced=(correct / scheduled(null) + c[alt, "reject"] / scheduled(alt)) / 2
        if scheduled(null) and scheduled(alt) else None,
    )


def finite_budget_values(item):
    for name in ("wall_s", "cpu_s", "peak_mib"):
        value = item[name]
        require((name != "wall_s" and value is None)
                or isinstance(value, (int, float)) and isfinite(value) and value >= 0,
                f"invalid {name}: {value}")


def qkey(query):
    return query["i"], query["j"], tuple(query["z"]), query["is_null"]


def stats_for_row(row, design, alpha, search_enabled, failures, strata):
    phases = row["live"], row["fixed"]
    live, fixed = phases
    active = live["status"] != "not_scheduled"
    require(active == search_enabled, "search scheduled for wrong data set")
    ok = live["status"] == "ok"
    require(live["status"] in FAIL_SEARCH | {"ok", "not_scheduled"}, "unexpected search status")
    finite_budget_values(fixed)
    if active:
        finite_budget_values(live)
        if not ok:
            failures["search", live["status"], live.get("error", "")] += 1
    if ok:
        observed = edge_set(live["edges"], design["width"])
        graph, oracle = scores(observed, design["graph"]), scores(observed, design["oracle"])
    else:
        graph = oracle = dict(f1=0 if active else None, precision=None, recall=None, shd=None)
    queries = fixed["queries"]
    require([qkey(query) for query in queries] == design["queries"], "changed fixed queries")
    counts = Counter()
    for query in queries:
        label, status, p = query["is_null"], query["status"], query["p"]
        require(status in FAIL_FIXED | {"ok"}, "unexpected fixed-query status")
        require(0 <= p <= 1 if status == "ok" else p is None, "invalid fixed p-value")
        increments = {(label, "ok" if status == "ok" else "failed"): 1,
                      (label, "reject"): int(p is not None and p <= alpha)}
        counts.update(increments)
        flags = dict(order=len(query["z"]), constant_endpoint=bool(query["constant_endpoint"]),
                     absent_levels=bool(query["absent_levels"]), constant_z=bool(query["constant_z"]))
        for key in flags.items():
            strata[key].update(increments)
        if status != "ok":
            failures["fixed", status, query.get("error", "")] += 1
    return dict(row=row, status=live["status"], active=active, adj_f1=graph["f1"],
                oracle_f1=oracle["f1"], search_success=ok, precision=graph["precision"],
                recall=graph["recall"], adj_shd=graph["shd"], oracle_shd=oracle["shd"],
                exact_graph=graph["shd"] == 0, exact_oracle=oracle["shd"] == 0,
                complete_fixed=not counts[True, "failed"] and not counts[False, "failed"],
                counts=counts, **fixed_rates(counts))


def load_designs(plan, truth_dir, tables):
    designs = {}
    for case in plan["cases"]:
        name, panel = case["id"], case["panel"]
        path = truth_dir / f"{name}.json"
        model = read_json(path)
        variables = model["search_nodes"]
        local = dict(zip(variables, range(len(variables)), strict=True))
        require(model["source"] == name and 2 <= len(local) == len(variables)
                and all(0 <= i < len(model["names"]) for i in variables), f"bad fitted network: {name}")
        width = len(local)
        induced = {frozenset(local[k] for k in e) for e in model["graph"] if all(k in local for k in e)}
        graph = edge_set(model["search_graph"], width)
        require(graph == induced, f"search skeleton is not induced: {name}")
        oracle = edge_set(model["search_oracle"], width)
        queries = [qkey(q) for q in model["bank"]]
        require(len(queries) == len({(i, j, z) for i, j, z, _ in queries})
                and {q[-1] for q in queries} == {True, False}, f"invalid truth bank: {name}")
        graph_score = scores(oracle, graph)
        tables.row("oracle", dict(case=name), panel=panel, nodes=width,
                   graph_edges=len(graph), oracle_edges=len(oracle), adj_f1=graph_score.pop("f1"),
                   oracle_kind=model["oracle_kind"], oracle_queries=model["search_oracle_queries"],
                   **graph_score)
        designs[name] = dict(width=width, columns=len(model["names"]), graph=graph, oracle=oracle,
                             queries=queries, digest=digest(path))
    return designs


def read_trials(plan, plan_hash, raw, designs, binary=None):
    trials, dataset_fingerprints, schema_hashes = defaultdict(list), {}, {}
    strata = defaultdict(lambda: defaultdict(Counter))
    failures = defaultdict(Counter)
    source_versions = set()
    ordered_digests = sha256()
    blocks = [(case["id"], n, method, first)
              for case in plan["cases"] for n in plan["n"] for method in plan["panels"][case["panel"]]
              for first in range(0, plan["replicates"], plan["block"])]
    require(len(list(raw.glob("*.jsonl"))) == len(blocks), "incomplete raw shard set")
    for block_id, (name, n, method, first) in enumerate(blocks):
        content = (raw / f"{block_id:04d}.jsonl").read_bytes()
        ordered_digests.update(sha256(content).digest())
        records = iter(content.splitlines())
        header = json.loads(next(records))
        expected_header = dict(index=block_id, case=name, n=n, method=method, start=first,
                               plan_sha256=plan_hash, truth_sha256=designs[name]["digest"])
        require(all(header[k] == v for k, v in expected_header.items()), f"shard {block_id} header mismatch")
        source_versions.add(header["source_sha256"])
        schema = header["schema_sha256"]
        schema_hashes.setdefault(name, schema)
        require(schema_hashes[name] == schema, f"schema changes within source {name}")
        key = name, n, method
        rows = list(map(json.loads, records))
        reps = list(range(first, min(first + plan["block"], plan["replicates"])))
        require([r["rep"] for r in rows] == reps, f"shard {block_id} missing or duplicate rows")
        for row in rows:
            require((row["case"], row["n"], row["method"]) == key, f"row in wrong shard {block_id}")
            dataset = name, n, row["rep"]
            checksum = row["data_sha256"]
            require(len(checksum) == 64 and int(checksum, 16) >= 0, "invalid data digest")
            flags = tuple((q["constant_endpoint"], q["constant_z"], q["absent_levels"])
                          for q in row["fixed"]["queries"])
            fingerprint = checksum, row["constant_columns"], row["absent_levels"], flags
            require(fingerprint == dataset_fingerprints.setdefault(dataset, fingerprint),
                    f"different data or preprocessing flags across methods for {dataset}")
            search = (n in plan.get("search_n", plan["n"])
                      and row["rep"] < plan.get("search_replicates", plan["replicates"]))
            trials[key].append(stats_for_row(row, designs[name], plan["alpha"], search, failures[key], strata[key]))
    require(len(source_versions) == 1, "mixed runner source versions")
    require(len({v[0] for v in dataset_fingerprints.values()}) == len(dataset_fingerprints),
            "same data content is assigned to different scheduled draws")
    if binary:
        for name, checksum in schema_hashes.items():
            require(digest(binary / name / "schema.tsv") == checksum, f"schema bytes differ for {name}")
        for (name, n, rep), expected in dataset_fingerprints.items():
            p = designs[name]["columns"]
            chunk = (binary / name / f"n{n}-r{rep:02d}.bin").read_bytes()
            require(len(chunk) == n * p * 8, f"array file length mismatch for {name} {n} {rep}")
            shape_and_type = f"(({n}, {p}), '<f8')".encode()
            require(sha256(shape_and_type + chunk).hexdigest() == expected[0],
                    f"array bytes differ for {name} {n} {rep}")
    return trials, strata, failures, dict(
        blocks=len(blocks), trials=sum(map(len, trials.values())), datasets=len(dataset_fingerprints),
        source_sha256=next(iter(source_versions)), schema_sha256=schema_hashes,
        ordered_shard_digests_sha256=ordered_digests.hexdigest())


def average(values):
    valid = [value for value in values if value is not None]
    return mean(valid) if valid else None


def percentile(values, p):
    points = sorted(value for value in values if value is not None)
    if not points:
        return None
    index = p * (len(points) - 1)
    left = floor(index)
    return points[left] + (index - left) * (points[min(left + 1, len(points) - 1)] - points[left])


def validate_cells(plan, trials, strata, failures, tables):
    cells = {}
    totals = Counter()
    panel_of = {case["id"]: case["panel"] for case in plan["cases"]}
    for (name, n, method), rows in trials.items():
        searches = [r for r in rows if r["active"]]
        successes = [r for r in searches if r["search_success"]]
        rates = fixed_rates(sum((r["counts"] for r in rows), Counter()))
        expected = dict(panel=panel_of[name], scheduled=len(rows), scheduled_search=len(searches),
                        completed_search=len(successes),
                        fixed_complete=sum(r["complete_fixed"] for r in rows), **rates)
        for field in ("adj_f1", "oracle_f1", "adj_shd", "oracle_shd", "precision", "recall"):
            expected[field + "_success"] = average(r[field] for r in successes)
        for field in ("adj_f1", "oracle_f1", "search_success", "exact_graph", "exact_oracle"):
            expected[field] = average(r[field] for r in searches)
        expected["requests_attempted_mean"] = average(r["row"]["live"]["requests"] for r in searches)
        for field in ("constant", "absent"):
            flag = "constant_columns" if field == "constant" else "absent_levels"
            expected[field + "_datasets"] = sum(bool(r["row"][flag]) for r in rows)
        for status in FAIL_SEARCH:
            expected["search_" + status] = sum(r["status"] == status for r in searches)
        for phase, raw, subset, flag in (("search", "live", searches, "search_success"),
                                         ("fixed", "fixed", rows, "complete_fixed")):
            warm = [r for r in subset if r["row"][raw]["warm"]]
            completed = [r["row"][raw] for r in warm if r[flag]]
            expected[f"{phase}_warm_complete"] = len(completed)
            expected[f"{phase}_warm_attempted"] = len(warm)
            for clock, p, field in (("wall", .5, "p50"), ("wall", .95, "p95"), ("cpu", .5, "p50")):
                expected[f"{phase}_warm_{clock}_{field}_s"] = percentile(
                    [r[clock + "_s"] for r in completed], p)
            expected[f"{phase}_warm_attempt_wall_p50_s"] = percentile(
                [r["row"][raw]["wall_s"] for r in warm], .5)
            rss = (r["row"][raw]["peak_mib"] for r in subset)
            expected[f"{phase}_max_rss_mib"] = max((v for v in rss if v is not None), default=None)
        tables.row("methods", dict(case=name, n=n, method=method), **expected)
        for axis, value in strata[name, n, method]:
            tables.row("strata", dict(case=name, n=n, method=method, stratum=axis, value=value),
                       **fixed_rates(strata[name, n, method][axis, value]))
        for (phase, status, message), count in failures[name, n, method].items():
            tables.row("failures", dict(case=name, n=n, method=method, phase=phase,
                                        status=status, error=message), count=count)
        totals.update(scheduled_searches=len(searches), completed_searches=len(successes),
                      scheduled_fixed_queries=rates["null_queries"] + rates["alt_queries"],
                      completed_fixed_queries=rates["null_ok"] + rates["alt_ok"])
        for parity, keeps in [(None, rows), (0, rows[::2]), (1, rows[1::2])]:
            cells[name, n, method, parity] = {
                field: average(r[field] for r in keeps if field == "balanced" or r["active"])
                for field in METRICS}
    return cells, totals


def try_metric_delta(a, b):
    return a - b if a is not None and b is not None else None


def validate_choices(plan, cells, development, tables):
    by_type = defaultdict(list)
    for case in plan["cases"]:
        by_type[case["panel"]].append(case["id"])
    pools = defaultdict(list)
    for panel, networks in by_type.items():
        methods = plan["panels"][panel]
        for name in networks:
            peers = [source for source in networks if source != name]
            for n in plan["n"]:
                all_draws = {method: cells[name, n, method, None] for method in methods}
                for reference in {DEFAULT[panel], "gfcm_author"} & set(methods):
                    for method in methods:
                        if method != reference:
                            tables.row("paired", dict(case=name, n=n, method=method, reference=reference),
                                       panel=panel, **{
                                           field: try_metric_delta(all_draws[method][field], all_draws[reference][field])
                                           for field in METRICS})
                splits = {"even_to_odd": 0, "odd_to_even": 1}
                if development:
                    splits["development"] = None
                for split, parity in splits.items():
                    eval_parity = None if parity is None else 1 - parity
                    eval_metrics = {method: cells[name, n, method, eval_parity] for method in methods}
                    f1 = {method: eval_metrics[method]["adj_f1"] for method in methods}
                    if all(v is None for v in f1.values()):
                        continue
                    choices = {"uniform": methods, "hindsight": winners(f1)}
                    for rule, metric in (("fixed", "balanced"), ("pilot", "adj_f1")):
                        if parity is None:
                            choices[rule] = development[panel, n, rule]
                        else:
                            training_scores = {method: mean(cells[peer, n, method, parity][metric]
                                                            for peer in peers) for method in methods}
                            choices[rule] = winners(training_scores)
                    for rule, method in (("typed_default", DEFAULT[panel]), ("gfcm", "gfcm_author")):
                        if method in methods:
                            choices[rule] = [method]
                    meta = dict(split=split, case=name, n=n)
                    pool_label = "|".join(peers) if parity is not None else "development generators"
                    contrast_values = {}
                    for rule, selected in choices.items():
                        outcome = {metric: mean(eval_metrics[m][metric] for m in selected)
                                   for metric in METRICS}
                        tables.row("choices", dict(**meta, rule=rule), panel=panel, peers=pool_label,
                                   methods="|".join(m for m in methods if m in selected),
                                   regret=max(f1.values()) - outcome["adj_f1"], **outcome)
                        contrast_values[rule] = outcome["adj_f1"]
                        if rule in ("fixed", "pilot"):
                            for method in methods:
                                tables.row("selection_weights", dict(**meta, rule=rule, method=method),
                                           panel=panel, peers=pool_label,
                                           weight=(1 / len(selected) if method in selected else 0))
                    for first, second in CONTRASTS:
                        if first in choices and second in choices:
                            contrast = first + "_minus_" + second
                            difference = contrast_values[first] - contrast_values[second]
                            tables.row("transfer", dict(**meta, contrast=contrast), panel=panel,
                                       peers=pool_label, adj_f1=difference)
                            for group in (panel, "all"):
                                pools[split, group, contrast].append(difference)
    for (split, pool, contrast), differences in pools.items():
        tables.row("transfer_overview", dict(split=split, pool=pool, contrast=contrast),
                   cells=len(differences), adj_f1=mean(differences),
                   higher=sum(v > 1e-12 for v in differences),
                   tied=sum(abs(v) <= 1e-12 for v in differences),
                   lower=sum(v < -1e-12 for v in differences))


def verify(plan_path, truth_dir, raw, results, development=None, binary=None):
    plan, plan_hash = read_json(plan_path), digest(plan_path)
    receipt = read_json(results / "summary.json")
    outputs = receipt["tables"]
    for name, checksum in outputs.items():
        require(digest(results / name) == checksum, f"summary table digest mismatch: {name}")
    tables = Tables(results)
    designs = load_designs(plan, truth_dir, tables)
    dev = locked_choices(development, plan, plan_hash)
    trials, strata, failures, replay = read_trials(plan, plan_hash, raw, designs, binary)
    cells, totals = validate_cells(plan, trials, strata, failures, tables)
    validate_choices(plan, cells, dev, tables)
    for table in tables.remaining:
        require(not tables.remaining[table], f"unexpected rows in {table}: {list(tables.remaining[table])[:3]}")
    require(set(outputs) == {table + ".csv" for table in tables.remaining},
            "summary receipt table list differs from the checked tables")
    summary_code = ROOT / "extension/summarize_networks.py"
    provenance_runner = sorted((ROOT / "ci_benchmark").glob("*.py"))
    provenance_runner += [ROOT / "extension/networks.py", ROOT / "extension/one_cpu.py",
                          ROOT / "extension/network_export.R"]
    records = [f"{p.relative_to(ROOT)}\t{digest(p)}\n" for p in provenance_runner]
    require(sha256("".join(records).encode()).hexdigest() == replay["source_sha256"],
            "runner on disk differs from the one recorded by the jobs")
    replay.update(totals, plan_sha256=plan_hash, summary_code_sha256=digest(summary_code),
                  development_sha256=digest(development) if development else None,
                  truth_hashes={name: item["digest"] for name, item in designs.items()})
    for key, value in replay.items():
        require(receipt[key] == value, f"summary provenance or total mismatch in {key}")
    return dict(**replay, checked_rows=dict(tables.checked), all_table_hashes=dict(outputs),
                raw_binary_data_checked=binary is not None,
                verification_code_sha256=digest(Path(__file__)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "truth", "raw", "results"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--development", type=Path)
    parser.add_argument("--data", type=Path, help="verify exported matrix bytes and schema")
    parser.add_argument("--emit", type=Path)
    args = parser.parse_args()
    report = verify(args.plan, args.truth, args.raw, args.results, args.development, args.data)
    output = json.dumps(report, sort_keys=True, indent=2)
    if args.emit is not None:
        with args.emit.open("x") as stream:
            stream.write(output + "\n")
    print(output)
