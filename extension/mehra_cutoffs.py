"""Compare the archived nominal searches with reference-null cutoffs on MEHRA."""

import argparse
from collections import Counter
import csv
import json
import math
import multiprocessing
import os
from pathlib import Path
import platform
from time import perf_counter, process_time

import numpy as np

from ci_benchmark.graph import pc_stable
from extension import calibrate_networks as calibration
from extension import networks, summarize_networks as stats
from extension.network_matched_bank import archived_draw_digests, read_json, source_key, write_csv


ROOT = Path(__file__).resolve().parents[1]


def reference_boundary(rows, parity, alpha):
    reference = [p for row in rows[parity::2] for p in row["null_p"]]
    boundary = calibration.threshold(reference, alpha)
    stats.require(boundary is not None, "missing reference null p-values")
    return boundary, reference


def same_rates(observed, published):
    for field, value in observed.items():
        expected = published[field]
        stats.require((value is None and not expected)
                      or (value is not None and math.isclose(value, float(expected), abs_tol=1e-12)),
                      f"standalone calibration archive disagrees at {field}")


def fixed_rates(model, rows, parity, alpha, published):
    boundary, reference = reference_boundary(rows, parity, alpha)
    result = dict(model, native_alpha=alpha, cutoff=boundary.cutoff, fraction_at_cutoff=boundary.fraction,
                  reference_null_scheduled=len(reference), reference_null_valid=sum(p is not None for p in reference),
                  reference_null_below=boundary.below, reference_null_ties=boundary.tied)
    same_rates(dict(cutoff=boundary.cutoff, tie_fraction=boundary.fraction, reference_below_cutoff=boundary.below,
                    reference_at_cutoff=boundary.tied, reference_null_scheduled=len(reference),
                    reference_null_valid=result["reference_null_valid"]), published)
    strict_boundary = calibration.Boundary(boundary.cutoff, 0., boundary.below, boundary.tied)
    for label, key in (("type_i", "null_p"), ("power", "alt_p")):
        evaluation = [p for row in rows[1 - parity::2] for p in row[key]]
        archive_rates = calibration.describe(label, calibration.evaluate(evaluation, alpha, boundary))
        same_rates(archive_rates, published)
        strict_rates = calibration.evaluate(evaluation, alpha, strict_boundary)
        result.update(archive_rates)
        result[f"heldout_{label}_ties"] = sum(p == boundary.cutoff for p in evaluation)
        result[f"strict_{label}_rejections"] = strict_rates.calibrated
        result[f"strict_{label}_valid_rate"] = strict_rates.calibrated / strict_rates.valid if strict_rates.valid else None
    return result


class TraceDraw:
    def __init__(self, draw):
        self.draw = draw
        self.constant = draw.constant
        self.answers = []

    def flags(self, i, j, z):
        return self.draw.flags(i, j, z)

    def evaluate(self, method, i, j, z):
        p = self.draw.evaluate(method, i, j, z)
        stats.require(math.isfinite(p) and 0 <= p <= 1, "invalid search p-value")
        self.answers.append((i, j, z, float(p)))
        return p


def cutoff_work(connection, inherited_end, method, truth, plan, budget):
    """Run the original worker's live search and preserve its uncached answers."""
    inherited_end.close()
    completed = 0
    while request := connection.recv():
        track, data = request
        stats.require(track == "live", "cutoff worker accepts only live searches")
        connection.send(("start", bool(completed)))
        started, cpu = perf_counter(), process_time()
        draw = TraceDraw(data)
        result = networks.live(lambda event, value: connection.send((event, value)), method, draw,
                               truth["search_nodes"], plan["alpha"], plan["max_order"], budget)
        result.update(wall_s=perf_counter() - started, cpu_s=process_time() - cpu,
                      peak_mib=networks.peak_rss_mib(), answers=draw.answers)
        connection.send(("done", result))
        completed += 1
    connection.close()


class CutoffWorker(networks.Worker):
    def start(self):
        # Same isolated backend lifecycle and call deadlines as the original searches.
        context = multiprocessing.get_context("fork")
        self.connection, child = context.Pipe()
        self.process = context.Process(target=cutoff_work, args=(child, self.connection, *self.arguments))
        self.process.start()
        child.close()


def replay_trace(result, draw, truth, cutoff, max_order):
    if "answers" not in result:
        return None
    trace = {(i, j, tuple(z)): p for i, j, z, p in result["answers"]}
    stats.require(len(trace) == len(result["answers"]), "duplicate uncached graph query")
    if result["status"] == "ok":
        nodes = truth["search_nodes"]
        visited = set()

        def lookup(i, j, z):
            key = nodes[i], nodes[j], tuple(nodes[k] for k in z if not draw.constant[nodes[k]])
            visited.add(key)
            return trace[key]

        replay = pc_stable(len(nodes), lookup, math.nextafter(cutoff, -math.inf), max_order)
        stats.require(sorted(replay.skeleton) == result["edges"] and visited == set(trace)
                      and sum(replay.calls_by_order) == result["requests"], "recorded graph search did not replay")
    return sum(p == cutoff for p in trace.values())


def run_searches(plan, manifest, truth, design, draws, rates, dest):
    unique_queries = Counter()
    results = {}
    with (dest / "trials.jsonl").open("x") as raw_out:
        for method, fixed in rates.items():
            cutoff = fixed["cutoff"]
            strict_plan = dict(plan, alpha=math.nextafter(cutoff, -math.inf))
            rows = []
            for start in range(0, plan["replicates"], plan["block"]):
                worker = CutoffWorker(method, truth, strict_plan, plan["max_queries"])
                try:
                    for rep in range(start + 1 - manifest["reference_parity"], start + plan["block"], 2):
                        draw, digest = draws[rep]
                        phase = worker.execute("live", draw, ())
                        ties = replay_trace(phase, draw, truth, cutoff, plan["max_order"])
                        ok = phase["status"] == "ok"
                        edges = stats.edges(phase["edges"], design["nodes"]) if ok else set()
                        f1, precision, recall, _ = stats.graph_scores(edges, design["graph"])
                        oracle_f1, _, _, _ = stats.graph_scores(edges, design["oracle"])
                        rows.append(dict(rep=rep, adj_f1=f1 if ok else 0., oracle_f1=oracle_f1 if ok else 0.,
                                         precision=precision if ok else None, recall=recall if ok else None,
                                         search_success=ok, search_status=phase["status"],
                                         recorded_ties=ties, search_wall_s=phase["wall_s"]))
                        unique_queries[method] += len(phase.get("answers", ()))
                        print(json.dumps(dict(method=method, rep=rep, data_sha256=digest, cutoff=cutoff,
                                              exact_ties=ties, live=phase), allow_nan=False), file=raw_out, flush=True)
                        print(method, rep, phase["status"], flush=True)
                finally:
                    worker.close(graceful=True)
            results[method] = rows
    return results, unique_queries


def paired_results(meta, methods, native, calibrated, indices):
    summaries, contrasts = [], []
    series = {}
    for method in methods:
        stats.require([r["rep"] for r in native[method]] == [r["rep"] for r in calibrated[method]],
                      "graph outcomes must use the same replicates")
        for mode, rows in (("native", native[method]), ("calibrated", calibrated[method])):
            successes = [r for r in rows if r["search_success"]]
            prec_defined = [r["precision"] for r in successes if r["precision"] is not None]
            recall_defined = [r["recall"] for r in successes if r["recall"] is not None]
            tie_counts = [r["recorded_ties"] for r in rows if r.get("recorded_ties") is not None]
            summary = dict(meta, method=method, mode=mode, scheduled=len(rows), completed=len(successes),
                           defined_precision=len(prec_defined), defined_recall=len(recall_defined),
                           precision_completed=float(np.mean(prec_defined)) if prec_defined else None,
                           recall_completed=float(np.mean(recall_defined)) if recall_defined else None,
                           adaptive_searches_with_recorded_ties=len(tie_counts),
                           unique_adaptive_exact_ties=sum(tie_counts) if tie_counts else None)
            for metric in ("adj_f1", "oracle_f1"):
                values = np.array([[r[metric]] for r in rows])
                samples = stats.empirical_means(values, indices)[:, 0]
                series[mode, method, metric] = samples
                summary[metric] = float(samples[0])
                stats.intervals(summary, metric, samples[1:])
            summaries.append(summary)

    reference, pilot = methods
    for name, add, subtract in [
        *((f"calibrated_minus_native_{method}", [("calibrated", method)], [("native", method)])
          for method in methods),
        ("native_pilot_minus_fixed", [("native", pilot)], [("native", reference)]),
        ("calibrated_pilot_minus_fixed", [("calibrated", pilot)], [("calibrated", reference)]),
        ("calibrated_minus_native_gap", [("calibrated", pilot), ("native", reference)],
         [("calibrated", reference), ("native", pilot)]),
    ]:
        row = dict(meta, contrast=name)
        for metric in ("adj_f1", "oracle_f1"):
            diff = sum(series[mode, method, metric] for mode, method in add) - sum(
                series[mode, method, metric] for mode, method in subtract)
            row[metric] = float(diff[0])
            stats.intervals(row, metric, diff[1:])
        contrasts.append(row)
    return summaries, contrasts


def run(manifest_path, truth_dir, data, raw, destination):
    stats.require(not destination.exists(), "use a fresh output directory")
    if hasattr(os, "sched_getaffinity"):
        stats.require(len(os.sched_getaffinity(0)) == 1, "bind the process tree to one CPU")
    manifest = read_json(manifest_path)
    case, n = manifest["case"], manifest["n"]
    parity, methods = manifest["reference_parity"], manifest["methods"]
    stats.require(manifest["strict_boundary"] is True and len(methods) == len(set(methods)) == 2,
                  "expected two distinct methods and a strict boundary")
    archive_root = ROOT / "results/networks"
    plan = read_json(ROOT / "suites/networks.json", manifest["archive_plan_sha256"])
    stats.require(plan["block"] % 2 == 0 and plan["replicates"] % plan["block"] == 0,
                  "search blocks must preserve the frozen reference/evaluation split")
    archive = read_json(archive_root / "summary.json", manifest["archive_summary_sha256"])
    stats.require(networks.source_id() == archive["source_sha256"], "external-network runner source changed")
    choices_path = archive_root / "matched-bank/choices.csv"
    calibration_path = archive_root / "calibration.csv"
    stats.require(stats.digest(choices_path) == manifest["archive_selection_sha256"]
                  and stats.digest(calibration_path) == manifest["archive_calibration_sha256"],
                  "published selection or calibration changed")
    truth = read_json(truth_dir / f"{case}.json", archive["truth_hashes"][case])
    designs = stats.load_truth(plan, truth_dir)
    groups, _, _, receipt = stats.check_raw(plan, archive["plan_sha256"], raw, designs, keep_fixed_p=True)
    stats.require(all(archive.get(key) == value for key, value in receipt.items())
                  and all(archive["truth_hashes"][name] == design["sha256"] for name, design in designs.items()),
                  "archived trials differ from their frozen receipt")
    split = ("even_to_odd", "odd_to_even")[parity]
    meta = dict(case=case, n=n, split=split)
    with calibration_path.open() as stream:
        published_rates = {r["method"]: r for r in csv.DictReader(stream)
                           if (r["case"], int(r["n"]), r["split"]) == (case, n, split)}
    rates = {method: fixed_rates(dict(meta, method=method), groups[case, n, method], parity, plan["alpha"],
                                 published_rates[method]) for method in methods}
    native = {method: groups[case, n, method][1 - parity::2] for method in methods}
    with choices_path.open() as stream:
        published_choices = {r["rule"]: r for r in csv.DictReader(stream)
                             if r["comparison"] == "recorded_ceiling" and
                             (r["case"], int(r["n"]), r["split"]) == (case, n, split)}
    for rule, method in zip(("matched_fixed", "pilot"), methods, strict=True):
        expected = published_choices[rule]
        stats.require(expected["methods"] == method and math.isclose(
            stats.mean_field(native[method], "adj_f1"), float(expected["adj_f1"]), abs_tol=1e-12),
            "historical target method or native score did not reproduce")
    schema = data / case / "schema.tsv"
    stats.require(stats.digest(schema) == archive["schema_sha256"][case], "target schema changed")
    cards = networks.read_schema(schema, truth)
    draw_digests = archived_draw_digests(plan, raw, [case], n, methods, 1 - parity)
    draws = {}
    for rep in range(1 - parity, plan["replicates"], 2):
        values, constant, absent = networks.read_draw(data / case / f"n{n}-r{rep:02d}.bin", n, cards)
        digest = networks.data_digest(values)
        stats.require(digest == draw_digests[case, rep], "target data changed")
        draws[rep] = networks.Draw(values, constant, absent, truth["types"], (plan["seed"], source_key(case), n, rep)), digest

    destination.mkdir(parents=True)
    write_csv(destination / "boundaries.csv", list(rates.values()))
    calibrated, unique_queries = run_searches(plan, manifest, truth, designs[case], draws, rates, destination)
    case_id = next(i for i, c in enumerate(plan["cases"]) if c["id"] == case)
    indices = stats.sample_indices(plan, case_id, n, 1 - parity, len(draws))
    summaries, contrasts = paired_results(meta, methods, native, calibrated, indices)
    write_csv(destination / "summary.csv", summaries)
    write_csv(destination / "contrasts.csv", contrasts)
    output = dict(manifest_sha256=stats.digest(manifest_path), code_sha256=stats.digest(Path(__file__)),
                  archive_summary_sha256=manifest["archive_summary_sha256"], runner_source_sha256=networks.source_id(),
                  host=platform.node(), cpu_model=networks.cpu_model(), python=platform.python_version(),
                  numpy=np.__version__, reference_draws_per_method=len(native[methods[0]]),
                  new_searches=sum(map(len, calibrated.values())), recorded_unique_queries=dict(unique_queries),
                  completed_searches=sum(r["search_success"] for rows in calibrated.values() for r in rows),
                  threshold="strict p < cutoff from the even reference null bank, ties do not reject",
                  intervals="paired target-draw bootstrap, conditional on these methods, cutoffs and network",
                  outputs={p.name: stats.digest(p) for p in sorted(destination.iterdir())})
    (destination / "receipt.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "truth", "data", "raw", "destination"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    run(args.manifest, args.truth, args.data, args.raw, args.destination)
