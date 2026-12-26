"""Export and replay compact paired graph scores for the MEHRA cutoff comparison."""

import argparse
import csv
import json
import math
from pathlib import Path

from extension import networks, summarize_networks as stats
from extension.mehra_cutoffs import paired_results
from extension.network_matched_bank import read_json, write_csv


ROOT = Path(__file__).resolve().parents[1]
MODES = ("native", "calibrated")
COLUMNS = ("rep", "method", "mode", "status", "predicted_edges", "true_positive", "oracle_true_positive",
           "recorded_ties")


def inputs(manifest_path, results):
    manifest = read_json(manifest_path)
    plan = read_json(ROOT / "suites/networks.json", manifest["archive_plan_sha256"])
    archive_root = ROOT / "results/networks"
    archive = read_json(archive_root / "summary.json", manifest["archive_summary_sha256"])
    receipt = read_json(results / "receipt.json")
    stats.require(receipt["manifest_sha256"] == stats.digest(manifest_path)
                  and receipt["archive_summary_sha256"] == manifest["archive_summary_sha256"]
                  and receipt["runner_source_sha256"] == archive["source_sha256"], "wrong MEHRA execution receipt")
    for name in ("summary.csv", "contrasts.csv"):
        stats.require(stats.digest(results / name) == receipt["outputs"][name], f"published {name} changed")
    oracle_path = archive_root / "oracle.csv"
    stats.require(stats.digest(oracle_path) == archive["tables"]["oracle.csv"], "published population counts changed")
    with oracle_path.open() as stream:
        truth = next(r for r in csv.DictReader(stream) if r["case"] == manifest["case"])
    return manifest, plan, archive, receipt, truth


def expected_keys(manifest, plan):
    parity = 1 - manifest["reference_parity"]
    return [(rep, method, mode) for rep in range(parity, plan["replicates"], 2)
            for method in manifest["methods"] for mode in MODES]


def edge_counts(rep, method, mode, live, design, ties):
    status = live["status"]
    stats.require(status in stats.LIVE_STATUS - {"not_scheduled"}, "unknown target search status")
    counts = (None,) * 3
    if status == "ok":
        observed = stats.edges(live["edges"], design["nodes"])
        counts = len(observed), len(observed & design["graph"]), len(observed & design["oracle"])
    return dict(zip(COLUMNS, (rep, method, mode, status, *counts, ties), strict=True))


def recover_counts(manifest, plan, archive, truth_dir, raw, results, receipt, population):
    designs = stats.load_truth(plan, truth_dir)
    case, n, methods = manifest["case"], manifest["n"], manifest["methods"]
    design = designs[case]
    _, _, _, observed = stats.check_raw(plan, archive["plan_sha256"], raw, designs)
    stats.require(all(archive.get(key) == value for key, value in observed.items())
                  and all(archive["truth_hashes"][name] == d["sha256"] for name, d in designs.items()),
                  "archived trials differ from their frozen receipt")
    stats.require((design["nodes"], len(design["graph"]), len(design["oracle"])) ==
                  tuple(int(population[key]) for key in ("nodes", "graph_edges", "oracle_edges")),
                  "population graph counts differ from the public oracle table")
    native, calibrated, digests = {}, {}, {}
    for index, (item, size, method, _) in enumerate(networks.schedule(plan)):
        if (item["id"], size) != (case, n) or method not in methods:
            continue
        with (raw / f"{index:04d}.jsonl").open() as stream:
            next(stream)
            for line in stream:
                row = json.loads(line)
                rep = row["rep"]
                if rep % 2 != manifest["reference_parity"]:
                    native[rep, method] = edge_counts(rep, method, "native", row["live"], design, None)
                    digests[rep, method] = row["data_sha256"]
    trials = results / "trials.jsonl"
    stats.require(stats.digest(trials) == receipt["outputs"][trials.name], "calibrated raw trials changed")
    with trials.open() as stream:
        for line in stream:
            row = json.loads(line)
            rep, method, live = row["rep"], row["method"], row["live"]
            key = rep, method
            stats.require(key in native and key not in calibrated and digests[key] == row["data_sha256"],
                          "duplicate or unpaired calibrated target trial")
            ties = sum(p == row["cutoff"] for _, _, _, p in live["answers"]) if "answers" in live else None
            stats.require(ties == row["exact_ties"], "wrong adaptive tie count")
            calibrated[key] = edge_counts(rep, method, "calibrated", live, design, ties)
    stats.require(calibrated.keys() == native.keys(), "missing calibrated target trials")
    tables = {"native": native, "calibrated": calibrated}
    return [tables[mode][rep, method] for rep, method, mode in expected_keys(manifest, plan)]


def search_scores(row, population):
    status, mode = row["status"], row["mode"]
    stats.require(status in stats.LIVE_STATUS - {"not_scheduled"}, "unknown target search status")
    predicted, correct, oracle_correct, ties = (int(row[k]) if row[k] not in (None, "") else None
                                                for k in COLUMNS[4:])
    stats.require((ties is None or ties >= 0) and (mode != "native" or ties is None), "invalid tie count")
    score = dict(rep=int(row["rep"]), search_success=status == "ok", recorded_ties=ties,
                 precision=None, recall=None, adj_f1=0., oracle_f1=0.)
    if not score["search_success"]:
        stats.require(predicted is correct is oracle_correct is None, "failed search has edge counts")
        return score
    graph_edges, oracle_edges = (int(population[k]) for k in ("graph_edges", "oracle_edges"))
    pairs = math.comb(int(population["nodes"]), 2)
    stats.require(predicted is not None and 0 <= predicted <= pairs and (mode != "calibrated" or ties is not None),
                  "missing or invalid successful search counts")
    for count, reference in ((correct, graph_edges), (oracle_correct, oracle_edges)):
        stats.require(count is not None and max(0, predicted - (pairs - reference)) <= count <= min(predicted, reference),
                      "invalid recovered edge count")
    return dict(score, precision=correct / predicted if predicted else None,
                recall=correct / graph_edges if graph_edges else None,
                adj_f1=2 * correct / (predicted + graph_edges) if predicted or graph_edges else 1.,
                oracle_f1=2 * oracle_correct / (predicted + oracle_edges) if predicted or oracle_edges else 1.)


def assert_table(rows, path):
    with path.open() as stream:
        reader = csv.DictReader(stream)
        published = list(reader)
    stats.require(reader.fieldnames == list(rows[0]) and len(rows) == len(published), f"table shape changed: {path.name}")
    for i, (actual, expected) in enumerate(zip(rows, published, strict=True)):
        for field, value in actual.items():
            comparison = expected[field]
            agrees = (comparison == (str(value) if value is not None else "") if not isinstance(value, float)
                      else bool(comparison) and math.isclose(value, float(comparison), rel_tol=0, abs_tol=1e-12))
            stats.require(agrees, f"{path.name}, row {i + 1}, column {field} did not reproduce")


def verify(rows, manifest, plan, population, receipt, results):
    keys = expected_keys(manifest, plan)
    stats.require([(int(r["rep"]), r["method"], r["mode"]) for r in rows] == keys, "wrong paired trial grid or order")
    methods = manifest["methods"]
    grouped = {mode: {method: [] for method in methods} for mode in MODES}
    for row in rows:
        grouped[row["mode"]][row["method"]].append(search_scores(row, population))
    calibrated = grouped["calibrated"]
    stats.require(sum(map(len, calibrated.values())) == receipt["new_searches"] and
                  sum(r["search_success"] for method in methods for r in calibrated[method]) ==
                  receipt["completed_searches"], "paired grid differs from the execution receipt")
    case, n, parity = manifest["case"], manifest["n"], manifest["reference_parity"]
    split = ("even_to_odd", "odd_to_even")[parity]
    case_id = next(i for i, item in enumerate(plan["cases"]) if item["id"] == case)
    indices = stats.sample_indices(plan, case_id, n, 1 - parity, len(calibrated[methods[0]]))
    summaries, contrasts = paired_results(dict(case=case, n=n, split=split), methods, grouped["native"],
                                          calibrated, indices)
    assert_table(summaries, results / "summary.csv")
    assert_table(contrasts, results / "contrasts.csv")


def export(manifest_path, truth, raw, results, paired):
    stats.require(not paired.exists(), "use a fresh paired CSV destination")
    manifest, plan, archive, receipt, population = inputs(manifest_path, results)
    rows = recover_counts(manifest, plan, archive, truth, raw, results, receipt, population)
    verify(rows, manifest, plan, population, receipt, results)
    write_csv(paired, rows)
    print(f"Verified and exported {len(rows)} paired trial rows. SHA-256 {stats.digest(paired)}")


def replay(manifest_path, paired, results):
    manifest, plan, _, receipt, population = inputs(manifest_path, results)
    with paired.open() as stream:
        reader = csv.DictReader(stream)
        stats.require(reader.fieldnames == list(COLUMNS), "paired CSV fields changed")
        rows = list(reader)
    stats.require(all(tuple(row) == COLUMNS for row in rows), "invalid paired CSV row")
    verify(rows, manifest, plan, population, receipt, results)
    print(f"Reproduced summaries and paired contrasts from {len(rows)} rows. SHA-256 {stats.digest(paired)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, fields in (("export", ("manifest", "truth", "raw", "results", "paired")),
                            ("replay", ("manifest", "paired", "results"))):
        command_parser = commands.add_parser(command)
        for field in fields:
            command_parser.add_argument(field, type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.manifest, args.truth, args.raw, args.results, args.paired)
    else:
        replay(args.manifest, args.paired, args.results)
