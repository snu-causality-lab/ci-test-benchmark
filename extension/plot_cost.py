"""Render single-CPU scaling for the cold extension workload."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


LABELS = {
    "blitz_author": "BLITZ",
    "fastkci_author": "FastKCI",
    "kci_causal_learn": "KCI empirical",
    "rcot_causal_learn": "RCoT",
}


def plot(manifest, metrics, target):
    suite = json.loads(manifest.read_text())
    sizes = {case["id"]: case["n"] for case in suite["cases"] if case["id"].startswith("extension-scale-")}
    with metrics.open(newline="") as f:
        index = {
            (row["method"], sizes[row["case"]]): row
            for row in csv.DictReader(f)
            if row["case"] in sizes and row["split"] == "null"
            and row["calibration"] == "nominal" and float(row["alpha"]) == .05
        }
    figure, axes = plt.subplots(1, 2, figsize=(9.3, 4.5), layout="constrained")
    for axis, column, ylabel in (
        (axes[0], "p50_wall_s", "Method wall time (seconds)"),
        (axes[1], "p50_peak_rss_mib", "Worker peak RSS (MiB)"),
    ):
        for method, label in LABELS.items():
            xs = sorted(sizes.values())
            rows = [index[method, n] for n in xs]
            values = [float(r[column]) if r[column] else float("nan") for r in rows]
            line, = axis.plot(xs, values, "o-", label=label, linewidth=1.7, markersize=4)
            if column == "p50_wall_s":
                for n, value, row in zip(xs, values, rows):
                    if row["completed"] != row["attempted"] and row[column]:
                        axis.annotate(f"{row['completed']}/{row['attempted']}", (n, value),
                                      xytext=(4, 3), textcoords="offset points",
                                      color=line.get_color(), fontsize=8)
        axis.set_xscale("log", base=2)
        axis.set_xticks(sorted(sizes.values()), [str(n) for n in sorted(sizes.values())])
        axis.set_xlabel("Sample size")
        axis.set_ylabel(ylabel)
        axis.grid(axis="y", color="#dbe0e3", linewidth=0.7)
    axes[0].set_yscale("log")
    axes[1].legend(frameon=False, fontsize=8)
    figure.suptitle("Cold CI test scaling on one logical CPU")
    figure.supxlabel(
        "Five fresh null datasets at each sample size, with five conditioning variables. "
        "Points show medians over successful calls.",
        fontsize=8,
    )
    figure.savefig(target)
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("metrics", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.manifest, args.metrics, args.output)
