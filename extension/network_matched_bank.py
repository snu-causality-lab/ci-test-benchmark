"""Change only the fixed-query bank in one external-network selection cell."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from math import fsum, isfinite
import os
from pathlib import Path
import platform

import numpy as np

from ci_benchmark.graph import _d_separated, pc_stable
from extension import network_budget_replay as budget
from extension import networks, summarize_networks as stats
from extension.network_truth import Network, _truth


ROOT = Path(__file__).resolve().parents[1]


def source_key(source):
    return int.from_bytes(sha256(source.encode()).digest()[:4], "little")


def population_trace(network, truth, alpha, max_order):
    nodes = truth["search_nodes"]
    stats.require(nodes == sorted(network.ancestral_order(len(nodes)))
                  and [node.name for node in network.nodes] == truth["names"]
                  and [node.kind for node in network.nodes] == truth["types"],
                  "fitted model and archived search variables differ")
    trace = {}

    def oracle(i, j, z):
        query = nodes[i], nodes[j], tuple(nodes[k] for k in z)
        label = network.separated(*query)
        stats.require(label == _d_separated(network.edges, *query),
                      f"d-separation implementations differ for {query}")
        trace[query] = label
        return float(label)

    result = pc_stable(len(nodes), oracle, alpha, max_order)
    stats.require(sorted(result.skeleton) == [tuple(edge) for edge in truth["search_oracle"]]
                  and sum(result.calls_by_order) == truth["search_oracle_queries"],
                  "the source oracle does not reproduce the frozen fitted-network search")
    return trace


def matched_bank(network, truth, count, alpha, max_order, seed, minimum_witness):
    trace = population_trace(network, truth, alpha, max_order)
    rng = np.random.default_rng([seed, source_key(truth["source"])])
    bank = []
    for label in (True, False):
        # Cycle conditioning orders within each truth class. Draw without replacement
        # using only source-population labels, before any test results are loaded.
        pools = []
        for order in range(max_order + 1):
            keys = sorted(query for query in trace if trace[query] == label and len(query[2]) == order)
            pools.append(iter([keys[i] for i in rng.permutation(len(keys))]))
        selected = []
        while len(selected) < count // 2:
            before = len(selected)
            for pool in pools:
                for i, j, z in pool:
                    null, effect, proof = _truth(network, (i, j, z))
                    stats.require(null == label, f"population witness disagrees on {(i, j, z)}")
                    if null or (isfinite(effect) and effect >= minimum_witness):
                        selected.append(dict(i=i, j=j, z=list(z), is_null=null,
                                             effect=effect, proof=proof))
                        break
                if len(selected) == count // 2:
                    break
            stats.require(len(selected) > before, "oracle trace cannot fill the frozen class quota")
        bank.extend(selected)
    stats.require(count == len(bank) and any(not q["is_null"] and not q["z"] for q in bank),
                  "expected a complete bank including a verified marginal alternative")
    return bank, Counter(f"{'null' if label else 'alternative'}_order_{len(query[2])}"
                         for query, label in trace.items())


def read_json(path, expected=None):
    if expected is not None:
        stats.require(stats.digest(path) == expected, f"frozen input changed: {path.name}")
    return json.loads(path.read_text())


def archived_draw_digests(plan, raw, sources, n, panel, parity):
    digests = {}
    for index, (case, size, method, _) in enumerate(networks.schedule(plan)):
        name = case["id"]
        if name in sources and size == n and method == panel[0]:
            with (raw / f"{index:04d}.jsonl").open() as stream:
                next(stream)
                for line in stream:
                    row = json.loads(line)
                    if row["rep"] % 2 == parity:
                        digests[name, row["rep"]] = row["data_sha256"]
    return digests


def run_sources(plan, manifest, panel, truths, data, archive, digests, destination):
    n, parity = manifest["n"], manifest["training_parity"]
    rows = {}
    with (destination / "trials.jsonl").open("x") as out:
        for source, truth in truths.items():
            schema = data / source / "schema.tsv"
            stats.require(stats.digest(schema) == archive["schema_sha256"][source], "source schema changed")
            cards = networks.read_schema(schema, truth)
            draws = {}
            for rep in range(parity, plan["replicates"], 2):
                values, constant, absent = networks.read_draw(data / source / f"n{n}-r{rep:02d}.bin", n, cards)
                stats.require(networks.data_digest(values) == digests[source, rep], "source sample changed")
                draws[rep] = networks.Draw(values, constant, absent, truth["types"],
                                           (plan["seed"], source_key(source), n, rep))
            for method in panel:
                for start in range(0, plan["replicates"], plan["block"]):
                    worker = networks.Worker(method, truth, plan, plan["max_queries"])
                    try:
                        for rep in range(start + parity, min(start + plan["block"], plan["replicates"]), 2):
                            fixed = worker.execute("fixed", draws[rep], truth["bank"])
                            result = stats.observation(dict(fixed=fixed, live=dict(status="not_scheduled")),
                                                       {"keys": list(map(stats.qkey, truth["bank"]))},
                                                       plan["alpha"])
                            rows[source, method, rep] = dict(**result, fixed_wall_s=fixed["wall_s"],
                                                             fixed_warm=fixed["warm"])
                            print(json.dumps(dict(source=source, method=method, n=n, rep=rep,
                                                  data_sha256=digests[source, rep], fixed=fixed),
                                             allow_nan=False), file=out, flush=True)
                    finally:
                        worker.close(graceful=True)
                print(source, method, "complete", flush=True)
    return rows


def paired_choices(plan, manifest, panel, archived, matched):
    n, parity = manifest["n"], manifest["training_parity"]
    sources = list(manifest["sources"])
    original = budget.source_rounds(plan, archived, sources, n, panel, parity)
    changed = [[[matched[source, method, rep] for method in panel] for source in sources]
               for rep in range(parity, plan["replicates"], 2)]
    ceiling, prior = budget.get_choices(original, panel, stats.TYPED_DEFAULT["mixed"])
    original_costs = budget.round_costs(original, "fixed")
    changed_costs = budget.round_costs(changed, "fixed")
    default = prior["typed_default"].weights
    at_ceiling = {
        "original_fixed": prior["fixed"],
        "matched_fixed": budget.choose(changed, "fixed", changed_costs, ceiling, default),
        "pilot": prior["pilot"],
        "typed_default": prior["typed_default"],
    }
    training = {"recorded_ceiling": at_ceiling}
    for count in manifest["matched_draw_prefixes"]:
        stats.require(0 < count <= len(original), "invalid paired training prefix")
        training[f"same_{count}_draws"] = {
            "original_fixed": budget.choose(original[:count], "fixed", original_costs[:count],
                                            fsum(original_costs[:count]), default),
            "matched_fixed": budget.choose(changed[:count], "fixed", changed_costs[:count],
                                           fsum(changed_costs[:count]), default),
        }
    return ceiling, training


def write_csv(path, rows):
    with path.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(manifest_path, models, truth_dir, data, raw, destination):
    stats.require(not destination.exists(), "use a fresh output directory")
    if hasattr(os, "sched_getaffinity"):
        stats.require(len(os.sched_getaffinity(0)) == 1, "bind the process tree to one CPU")
    manifest = read_json(manifest_path)
    plan_path = ROOT / "suites/networks.json"
    archive_root = ROOT / "results/networks"
    plan = read_json(plan_path, manifest["archive_plan_sha256"])
    archive = read_json(archive_root / "summary.json", manifest["archive_summary_sha256"])
    stats.require(networks.source_id() == archive["source_sha256"], "external-network runner source changed")
    archived_choices = archive_root / "budget-replay/choices.csv"
    stats.require(stats.digest(archived_choices) == manifest["archive_budget_choices_sha256"],
                  "recorded budget choices changed")
    panel, n, parity = plan["panels"]["mixed"], manifest["n"], manifest["training_parity"]
    truths, banks = {}, {}
    for source, count in manifest["sources"].items():
        truth = read_json(truth_dir / f"{source}.json", archive["truth_hashes"][source])
        stats.require(count == len(truth["bank"]) and count % 2 == 0, "query count differs from the old bank")
        model = models / source
        bank, coverage = matched_bank(Network(model), truth, count, plan["alpha"], plan["max_order"],
                                      manifest["bank_seed"], manifest["minimum_dependence_witness"])
        banks[source] = dict(original=truth["bank"], matched=bank, trace_coverage=dict(coverage),
                             model_files={p.name: stats.digest(p) for p in sorted(model.glob("*.txt"))})
        truths[source] = dict(truth, bank=bank)
        networks.query_keys(truths[source], plan["max_order"])
    destination.mkdir(parents=True)
    (destination / "banks.json").write_text(json.dumps(banks, indent=2, allow_nan=False) + "\n")

    designs = stats.load_truth(plan, truth_dir)
    archived, _, _, receipt = stats.check_raw(plan, archive["plan_sha256"], raw, designs)
    stats.require(all(archive.get(key) == value for key, value in receipt.items())
                  and all(archive["truth_hashes"][name] == design["sha256"] for name, design in designs.items()),
                  "archived trials differ from their frozen receipt")
    digests = archived_draw_digests(plan, raw, truths, n, panel, parity)
    matched = run_sources(plan, manifest, panel, truths, data, archive, digests, destination)
    ceiling, training = paired_choices(plan, manifest, panel, archived, matched)
    target = manifest["target"]
    case_index = next(i for i, c in enumerate(plan["cases"]) if c["id"] == target)
    scores = stats.bootstrap_scores(plan, case_index, n, [archived[target, n, m] for m in panel], 1 - parity)
    choices, contrasts, training_rows = [], [], []
    for comparison, rules in training.items():
        meta = dict(comparison=comparison, case=target, n=n, split=budget.SPLITS[parity])
        cap = ceiling if comparison == "recorded_ceiling" else None
        choices.extend(budget.choices_for_cell(dict(meta, peers=len(truths)), panel, cap, rules, scores))
        names = [("matched_fixed", "original_fixed")]
        if comparison == "recorded_ceiling":
            names.extend([("pilot", "matched_fixed"), ("pilot", "original_fixed"),
                          ("matched_fixed", "typed_default")])
        for left, right in names:
            row = dict(meta, contrast=f"{left}_minus_{right}")
            weight_diff = rules[left].weights - rules[right].weights
            for field in (*budget.METRICS, "search_success"):
                values = scores[field] @ weight_diff
                row[field] = float(values[0])
                stats.intervals(row, field, values[1:])
            contrasts.append(row)
        for rule in ("original_fixed", "matched_fixed"):
            for i, method in enumerate(panel):
                for source in truths:
                    count = rules[rule].rounds
                    reps = list(range(parity, plan["replicates"], 2))[:count]
                    entries = [archived[source, n, method][r] if rule == "original_fixed"
                               else matched[source, method, r] for r in reps]
                    training_rows.append(dict(meta, rule=rule, source=source, method=method, rounds=count,
                                              mean_balanced_accuracy=fsum(r["balanced"] for r in entries) / count
                                              if count else None, weight=float(rules[rule].weights[i]),
                                              failed_phases=sum(r["failure_rate"] > 0 for r in entries)))

    with archived_choices.open() as stream:
        published = {r["rule"]: r for r in csv.DictReader(stream)
                     if (r["case"], int(r["n"]), r["split"]) == (target, n, budget.SPLITS[parity])}
    for row in choices:
        if row["comparison"] == "recorded_ceiling" and row["rule"] != "matched_fixed":
            expected = published["fixed" if row["rule"] == "original_fixed" else row["rule"]]
            stats.require(row["methods"] == expected["methods"]
                          and abs(row["adj_f1"] - float(expected["adj_f1"])) < 1e-12
                          and abs(ceiling - float(expected["budget_worker_s"])) < 1e-12,
                          "historical selection or target score did not reproduce")
    for name, rows in (("choices", choices), ("contrasts", contrasts), ("training", training_rows)):
        write_csv(destination / f"{name}.csv", rows)
    outputs = sorted(destination.iterdir())
    receipt = dict(manifest_sha256=stats.digest(manifest_path), code_sha256=stats.digest(Path(__file__)),
                   external_archive=manifest["archive_summary_sha256"], runner_source_sha256=networks.source_id(),
                   host=platform.node(), cpu_model=networks.cpu_model(), python=platform.python_version(),
                   numpy=np.__version__, source_phases=len(matched),
                   new_ci_attempts=sum(len(truths[s]["bank"]) for s, _, _ in matched),
                   new_searches=0, fresh_costs="source-only fixed-worker phases, no live phase warm-up",
                   paired_intervals="paired target draws conditional on choices and models",
                   outputs={p.name: stats.digest(p) for p in outputs})
    (destination / "receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "models", "truth", "data", "raw", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.manifest, args.models, args.truth, args.data, args.raw, args.destination)
