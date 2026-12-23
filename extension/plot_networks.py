"""Plot paired test-selection differences on the external networks."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import numpy as np


CONTRASTS = {
    "fixed_minus_pilot": "Fixed queries − pilot search",
    "fixed_minus_uniform": "Fixed queries − uniform choice",
    "pilot_minus_uniform": "Pilot search − uniform choice",
}
ROW_TITLES = {"development": "Choices from development simulations",
              "even_to_odd": "Choices from other external networks"}


def plot(plan, summary, destination):
    names = [case["id"] for case in plan["cases"]]
    sizes = plan["n"]
    with summary.open(newline="") as stream:
        rows = {(r["split"], r["contrast"], r["case"], int(r["n"])): float(r["adj_f1"]) * 100
                for r in csv.DictReader(stream)}
    matrices = {
        (split, contrast): np.array([[rows[split, contrast, name, n] for n in sizes]
                                     for name in names])
        for split in ROW_TITLES for contrast in CONTRASTS
    }
    limit = max(1., max(np.max(np.abs(matrix)) for matrix in matrices.values()))
    norm = TwoSlopeNorm(vcenter=0, vmin=-limit, vmax=limit)
    fig, axes = plt.subplots(2, 3, figsize=(12.3, 9.1), layout="constrained")
    for i, (split, subtitle) in enumerate(ROW_TITLES.items()):
        for j, (contrast, title) in enumerate(CONTRASTS.items()):
            ax = axes[i, j]
            matrix = matrices[split, contrast]
            image = ax.imshow(matrix, cmap="RdBu", norm=norm, aspect="auto")
            if j == 0:
                ax.set_ylabel(subtitle, weight="semibold", labelpad=11)
            if i == 0:
                ax.set_title(title, weight="semibold", fontsize=11, pad=12)
            ax.set_xticks(range(len(sizes)), [f"{n:,}" for n in sizes])
            ax.set_yticks(range(len(names)), [n.upper() for n in names] if j == 0 else [""] * len(names))
            ax.set_xlabel("Sample size")
            ax.tick_params(length=0)
            for spine in ax.spines.values():
                spine.set_visible(False)
            for row, col in np.ndindex(matrix.shape):
                value = matrix[row, col]
                label = f"{value:+.1f}" if abs(value) >= .05 else "0.0"
                ax.text(col, row, label, ha="center", va="center", fontsize=8,
                        color="white" if abs(value) > .67 * limit else "#20252b")
            for k in range(1, len(names)):
                if plan["cases"][k]["panel"] != plan["cases"][k - 1]["panel"]:
                    ax.axhline(k - .5, color="#51565e", linewidth=1.15)
    fig.suptitle("CI test choice on nine external networks", fontsize=16, weight="bold")
    fig.colorbar(image, ax=axes, shrink=.82, label="Difference in adjacency F1 (points)")
    fig.savefig(destination, dpi=180, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("plan", "summary", "destination"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    plot(json.loads(args.plan.read_text()), args.summary, args.destination)
