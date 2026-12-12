"""Summarize independent graph datasets, including paired PC-Stable differences."""

import argparse
import itertools
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from .metrics import write_table


def sample_summary(values):
    if not len(values):
        return None, None
    mcse = (
        float(np.std(values, ddof=1) / np.sqrt(len(values)))
        if len(values) > 1
        else None
    )
    return float(np.mean(values)), mcse


def fixed_rates(row, bank, alpha, order):
    fixed = row["fixed"]
    if fixed["status"] != "ok":
        return {}
    pairs = [
        (query, p)
        for query, p in zip(bank, fixed["pvalues"], strict=True)
        if len(query["z"]) == order
    ]
    result = {}
    for is_null, name in ((True, "type_i"), (False, "power")):
        flags = [p <= alpha for query, p in pairs if query["is_null"] == is_null]
        if flags:
            result[name] = sum(flags) / len(flags)
    return result


def rows_by_metric(source):
    data = defaultdict(dict)
    attempts = defaultdict(int)
    seen = set()
    edges = (
        source["dag_edges"]
        if "dag_edges" in source
        else source["weighted_edges_hundredths"]
    )
    graphs = set(edges)
    methods = set(source.get("methods", [row["method"] for row in source["rows"]]))
    expected = {
        (graph, method, rep)
        for graph in graphs
        for method in methods
        for rep in range(source["replicates"])
    }
    digests = {}
    for row in source["rows"]:
        graph, method, rep = row["graph"], row["method"], row["replicate"]
        key = (graph, method, rep)
        if key in seen:
            raise ValueError(f"duplicate graph replicate: {key}")
        seen.add(key)
        if source["schema_version"] >= 2:
            digest = row["data_sha256"]
            if not digest or digests.setdefault((graph, rep), digest) != digest:
                raise ValueError(f"unpaired graph datasets: {(graph, rep)}")

        live = row["pc_stable"]
        fixed = row["fixed"]
        metrics = {}
        if live["status"] == "ok":
            metrics.update(
                {
                    "skeleton_shd": live["skeleton_shd"],
                    "query_count": live["query_count"],
                    "pc_wall_s": live["wall_seconds"],
                    "pc_cpu_s": live["cpu_seconds"],
                    **{f"skeleton_{m}": v for m, v in live["skeleton"].items()},
                    **{
                        f"collider_{m}": v
                        for m, v in live["unshielded_colliders"].items()
                    },
                }
            )
        if fixed["status"] == "ok":
            metrics.update(
                {
                    "fixed_type_i": fixed["type_i_error"],
                    "fixed_power": fixed["power"],
                    "fixed_wall_s": fixed["wall_seconds"],
                    "fixed_cpu_s": fixed["cpu_seconds"],
                }
            )
            for order in range(source["max_order"] + 1):
                within_order = fixed_rates(
                    row, source["bank"][graph], source["alpha"], order
                )
                metrics.update(
                    {
                        f"fixed_{name}_z{order}": val
                        for name, val in within_order.items()
                    }
                )
        metrics["pc_completed"] = int(live["status"] == "ok")
        metrics["fixed_completed"] = int(fixed["status"] == "ok")
        for name, value in metrics.items():
            if value is not None:
                data[(graph, name, method)][rep] = value
        attempts[(graph, method)] += 1

    if not expected or seen != expected:
        raise ValueError("incomplete graph workload")
    return data, attempts


def aggregate(source):
    data, attempts = rows_by_metric(source)
    report, paired = [], []
    by_metric = defaultdict(dict)
    for (graph, metric, method), rep_values in sorted(data.items()):
        mean, mcse = sample_summary(list(rep_values.values()))
        report.append(
            {
                "graph": graph,
                "observation": source.get("observation", "identity"),
                "n": source["n"],
                "method": method,
                "metric": metric,
                "attempted": attempts[(graph, method)],
                "included": len(rep_values),
                "mean": mean,
                "mcse": mcse,
            }
        )
        by_metric[(graph, metric)][method] = rep_values

    for (graph, metric), methods in sorted(by_metric.items()):
        for left, right in itertools.combinations(sorted(methods), 2):
            common = sorted(methods[left].keys() & methods[right].keys())
            if not common:
                continue
            mean, mcse = sample_summary(
                [methods[left][rep] - methods[right][rep] for rep in common]
            )
            paired.append(
                {
                    "graph": graph,
                    "observation": source.get("observation", "identity"),
                    "n": source["n"],
                    "metric": metric,
                    "method_a": left,
                    "method_b": right,
                    "both_included": len(common),
                    "mean_a_minus_b": mean,
                    "paired_mcse": mcse,
                }
            )
    return report, paired


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("graph_result", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    graph_data = json.loads(args.graph_result.read_text())
    report, paired = aggregate(graph_data)
    args.output.mkdir(parents=True, exist_ok=False)
    write_table(args.output / "graph-metrics.csv", report)
    if paired:
        write_table(args.output / "graph-paired-differences.csv", paired)


if __name__ == "__main__":
    main()
