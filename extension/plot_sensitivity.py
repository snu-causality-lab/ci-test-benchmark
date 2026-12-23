"""Plot the primary continuous scenario from compact CSVs."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle

from extension.sensitivity import PLAN

INK, MUTED = "#132e41", "#475f6e"
WIDTHS = {"empirical": "Empirical", "median": "Median, all", "median_xy": "Median, XZ and Y",
          "median_z": "Median, Z only", "gp": "GP fit"}
NAMES = {"kci": "KCI", "rcot": "RCoT", "rcit": "RCIT", "gcm_krr": "GCM-KRR"}
SIZE = LinearSegmentedColormap.from_list("size", ["#f4f4ef", "#f2c484", "#d26b32", "#82291d"])
POWER = LinearSegmentedColormap.from_list("power", ["#eff4f5", "#b4e2db", "#429e98", "#054359"])


def plot(root, target):
    def read(name):
        with (root / name).open() as f:
            return [r for r in csv.DictReader(f) if r["case"] == PLAN["primary"]["case"]]

    table = {(r["method"], r["setting"], r["mode"], r["outcome"]): float(r["rate"]) for r in read("rates.csv")}
    times = {(r["method"], r["setting"]): float(r["median_ms"]) for r in read("resources.csv")}
    fig = plt.figure(figsize=(11.6, 10.3))
    ax = fig.add_axes([.02, .02, .96, .96])
    ax.set(xlim=(0, 11.6), ylim=(0, 23.45))
    ax.axis("off")

    def label(x, y, s, size=11.5, weight="normal", color=INK, ha="left"):
        ax.text(x, y, s, color=color, fontsize=size, weight=weight, ha=ha, va="center")

    label(.08, 22.94, "How much does the setting change the result?", 20, "bold")
    label(.08, 22.04, "Sign-changing dependence    /    288 observations    /    7 conditioning variables    /    Nominal level 5%", 11.7, color=MUTED)
    cells = (4.38, 5.81, 7.48, 8.91)
    for x, name in zip((5.095, 8.195, 10.64), ("Native", "Null-calibrated", "Wall time")):
        label(x, 20.9, name, 13, "bold", ha="center")
    for x, name in zip((.08, 1.53, *cells, 10.64), ("Test", "Setting", "Type I", "Power", "Type I", "Power", "Median")):
        label(x, 20.17, name, 11, "bold", MUTED, "left" if x < 3 else "center")
    y = 19.25
    for method, choices in PLAN["grid"].items():
        label(.08, y, NAMES[method], 12, "bold")
        for setting in choices:
            key = (method, str(setting))
            text = WIDTHS[setting] if method == "kci" else (
                f"Ridge {setting:g}" if method == "gcm_krr" else f"{setting} features")
            label(1.53, y, text)
            for j, x in enumerate(cells):
                mode = "native" if j < 2 else "matched"
                power = j % 2 == 1
                v = table[*key, mode, PLAN["primary"]["alternative"] if power else "null"]
                level = v if power else min(1., max(0., (v - .05) / .6) ** .55)
                color = (POWER if power else SIZE)(float(level))
                ax.add_patch(Rectangle((x-.703, y-.429), 1.406, .858, color=color, lw=0))
                label(x, y, f"{v:.1%}", 11.5, "bold", "white" if level > .7 else INK, "center")
            t = times[key]
            label(10.64, y, f"{t/1000:.2f} s" if t >= 1000 else f"{t:.1f} ms", 11.5, ha="center")
            y -= .9
        y -= .35
    label(.08, 1.15, "Orange shows Type I error above 5%. Teal shows higher power. Read each pair together.", 11.3, "bold")
    label(.08, .42, "400 reference nulls, 400 evaluation nulls and 200 alternatives. Time covers warm calls across the scenario.", 10.5, color=MUTED)
    fig.savefig(target, dpi=140, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.directory, args.output)
