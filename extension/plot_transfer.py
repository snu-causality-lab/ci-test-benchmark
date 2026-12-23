"""Plot paired adjacency F1 contrasts for CI tests selected on another generator."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, Normalize
import numpy as np


INK = "#102c3c"
SLATE = "#425b68"
CASES = {
    "random_order": "Random order",
    "random_monotone": "Random, monotone",
    "preferential_attachment": "Preferential attachment",
    "binary_fork": "Binary fork",
    "ordinal_collider": "Ordinal collider",
    "mixed_sinks": "Mixed sinks",
    "mixed_collider": "Mixed collider",
    "latent_double_collider": "Double collider",
    "latent_monotone": "Double, monotone",
    "latent_noncollider_chain": "Noncollider chain",
}
PANELS = {
    "fixed_minus_uniform": "Fixed queries − uniform",
    "pilot_minus_uniform": "Pilot search − uniform",
    "fixed_minus_pilot": "Fixed queries − pilot search",
}
SIZES = (100, 250, 500, 1000, 2000)


def read_contrasts(source):
    data = {}
    with source.open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = row["case"], int(row["n"])
            if key in data or key[0] not in CASES or key[1] not in SIZES:
                raise ValueError(f"duplicate or unknown target {key}")
            values = [float(row[k]) if row[k] != "" else np.nan for k in PANELS]
            if any(row[k] != "" and not -1 <= v <= 1 for k, v in zip(PANELS, values)):
                raise ValueError(f"invalid adjacency F1 difference for {key}")
            data[key] = values
    if len(data) != len(CASES) * len(SIZES):
        raise ValueError("expected one row per target and sample size")
    return 100 * np.array([[data[case, n] for n in SIZES] for case in CASES])


def plot(source, target):
    values = read_contrasts(source)
    # Use a single symmetric linear scale large enough for every observed contrast.
    limit = max(1, int(np.ceil(np.max(np.abs(values), where=np.isfinite(values), initial=0))))
    norm = Normalize(-limit, limit)
    cmap = LinearSegmentedColormap.from_list(
        "difference", ["#8c3306", "#e99854", "#f5f6f7", "#74c2ce", "#06436b"], N=257)
    cmap.set_bad("#e2e5ea")
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 9))
    fig.subplots_adjust(left=.217, right=.986, top=.765, bottom=.163, wspace=.065)
    fig.text(.015, .931, "Choosing a CI test on another data generator",
             color=INK, fontsize=24, weight="bold")
    fig.text(.985, .935, "Retrospective comparison", ha="right", color=SLATE, fontsize=14)
    fig.text(.016, .877, "Fixed queries rank tests by balanced accuracy. Pilot searches rank them by "
             "adjacency F1. Uniform gives each eligible test equal weight.", color=SLATE, fontsize=13)
    fig.text(.206, .830, "Target scenario", ha="right", color=INK, fontsize=15, weight="bold")
    fig.text(.206, .786, "Sample size   →", ha="right", color=SLATE, fontsize=13)
    for label, row in (("PC-Stable", 3), ("FCI", 8)):
        fig.text(.023, .765 - (row + .5) * .602 / len(CASES), label, rotation=90,
                 color=SLATE, fontsize=14, weight="bold", ha="center", va="center")
    for col, (ax, title) in enumerate(zip(axes, PANELS.values())):
        ax.text(.5, 1.108, title, transform=ax.transAxes, color=INK, fontsize=15,
                weight="bold", ha="center")
        image = ax.imshow(values[:, :, col], cmap=cmap, norm=norm, interpolation="nearest",
                          aspect="auto")
        ax.xaxis.tick_top()
        ax.set_xticks(range(len(SIZES)), [f"{n:,}" for n in SIZES], fontsize=13, color=SLATE)
        ax.set_yticks(range(len(CASES)), list(CASES.values()), fontsize=13, color=INK)
        ax.set_xticks(np.arange(-.5, len(SIZES)), minor=True)
        ax.set_yticks(np.arange(-.5, len(CASES)), minor=True)
        ax.grid(which="minor", color="white", linewidth=2)
        ax.axhline(6.5, color="white", linewidth=6)
        ax.tick_params(which="both", length=0, pad=9, labelleft=col == 0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        for (i, j), v in np.ndenumerate(values[:, :, col]):
            text = "—" if np.isnan(v) else "0.0" if abs(v) < .05 else f"{v:+.1f}".replace("-", "−")
            ax.text(j, i, text, ha="center", va="center", weight="bold", fontsize=13,
                    color="white" if abs(v) > .72 * limit else INK)
    fig.text(.016, .09, "Target adjacency F1 difference × 100", color=INK, fontsize=15, weight="bold")
    note = "Positive values favor the first rule."
    if np.isnan(values).any():
        note += "   —   Unavailable"
    fig.text(.016, .043, note, color=SLATE, fontsize=13)
    bar = fig.colorbar(image, cax=fig.add_axes([.575, .087, .398, .024]), orientation="horizontal",
                       ticks=np.linspace(-limit, limit, 5))
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0, pad=6, labelsize=12, colors=SLATE)
    fig.savefig(target, dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    plot(args.source, args.target)
