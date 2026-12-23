"""Draw the mixed-sink diagnostic from measured counts and fixed-query power."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np


LABELS = {"bf_lrt_tetrad": "BF-LRT", "dg_lrt_tetrad": "DG-LRT", "ffci_tetrad": "FFCI",
          "gfcm_author": "GFCM", "mxm_mm": "MXM"}
INK = "#122d3c"


def plot(source, target):
    with source.open() as stream:
        data = {(row["method"], int(row["n"])): row for row in csv.DictReader(stream)}
    sizes = sorted({n for _, n in data})
    if len(data) != 25 or any(r["scheduled"] != "48" or r["scheduled"] != r["fixed_target_ok"] or
                              r["scheduled"] != r["live_ok"] for r in data.values()):
        raise ValueError("the figure requires 25 complete cells")
    color = LinearSegmentedColormap.from_list("rate", ["#eff5f7", "#c4e6df", "#77c6bc", "#197d83", "#053a53"])
    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.2))
    fig.subplots_adjust(left=.097, right=.99, top=.655, bottom=.14, wspace=.11)
    fig.text(.017, .90, "PC-Stable on a mixed graph", color=INK, fontsize=20, weight="bold")
    fig.text(.018, .813, "48 paired datasets per sample size   /   Nominal level 5%   /   Each cell is a percentage",
             color="#425b68", fontsize=12)
    for column, (axis, title) in enumerate(zip(axes, ["Power for 1 and 2 given 3", "Edge 1–2 retained",
                                                       "Collider 0 → 2 ← 1 recovered"])):
        def rate(row):
            m = int(row["scheduled"])
            return (float(row["fixed_power"]), 1 - int(row["deleted_12"]) / m, int(row["recovered"]) / m)[column]
        values = np.array([[rate(data[method, n]) for n in sizes] for method in LABELS])
        axis.set_title(title, pad=10, color=INK, fontsize=13, weight="bold")
        axis.imshow(values, cmap=color, vmin=0, vmax=1, aspect="auto")
        axis.set_xticks(range(5), [f"{n:,}" for n in sizes], color=INK, fontsize=11)
        axis.set_yticks(range(5), list(LABELS.values()) if column == 0 else [""] * 5, color=INK, fontsize=12)
        axis.set_xticks(np.arange(-.5, 5), minor=True)
        axis.set_yticks(np.arange(-.5, 5), minor=True)
        axis.grid(which="minor", color="white", linewidth=2)
        axis.tick_params(which="both", length=0, pad=7)
        for spine in axis.spines.values():
            spine.set_visible(False)
        for (y, x), v in np.ndenumerate(values):
            axis.text(x, y, f"{round(v * 48) * 100 / 48:.0f}", ha="center", va="center",
                      fontsize=12, color="white" if v > .67 else INK, weight="bold")
    fig.text(.545, .016, "Sample size", ha="center", color="#425b68", fontsize=11)
    fig.savefig(target, dpi=156, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    plot(args.source, args.target)
