"""Plot paired null rejection for the nested conditioning sets."""

import argparse
import csv
from html import escape
from itertools import product
from pathlib import Path

from extension.plot_challenge import CATEGORIES, value_color


LABELS = {
    "fisher_all": "Fisher Z",
    "balanced_wide_1_gamma": "Balanced KCI, Z ×2, λ = 1",
    "gcm_linear": "OLS GCM",
    "gcm_krr": "Kernel ridge GCM",
    "rcot_causal_learn": "RCoT",
    "kci_causal_learn": "KCI, empirical",
    "cl_median_xy": "KCI, median XY",
}
DIMS = (2, 3, 20, 50, 100)
SIGNS = ("cancellation", "reinforcement")
RESULTS = Path(__file__).resolve().parents[1] / "results/sign-dimensions"


def add_rates(path, cells):
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            key = row["method"], int(row["dz"]), row["design"]
            p = int(row["rejections"]) / 2000
            if (key in cells or not 0 <= p <= 1 or p != float(row["rate"])
                    or row["scheduled"] != "2000" or row["completed"] != "2000"):
                raise ValueError("Invalid or incomplete rate")
            cells[key] = p


def render(path, defaults=None):
    cells, labels = {}, LABELS.copy()
    add_rates(path, cells)
    if defaults is not None:
        labels.update(gfcm_author="GFCM", ffci_tetrad="FFCI")
        add_rates(defaults, cells)
    if set(cells) != set(product(labels, DIMS, SIGNS)):
        raise ValueError("Unexpected grid")

    height = 180 + 36 * len(labels)
    result = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1090 {height}" role="img">',
              '<title>Native Type I error for each sign and conditioning dimension</title>',
              '<desc>Each pair shows near cancellation on the left and reinforcement on the right.</desc>',
              f'<rect width="1090" height="{height}" fill="white"/>',
              '<g font-family="Arial,Helvetica,sans-serif" font-variant-numeric="tabular-nums">']

    def text(x, y, label, size=16, color="#162c44", weight=400, anchor="middle"):
        result.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                      f'font-size="{size}" font-weight="{weight}">{escape(label)}</text>')

    def box(x, y, width, height, color):
        result.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="3" fill="{color}"/>')

    text(20, 33, "When two common causes cancel or reinforce each other", 23, weight=700, anchor="start")
    text(20, 60, "Native Type I error at 5%   /   2,000 paired draws   /   256 observations   /   two active covariates",
         16, "#47637d", anchor="start")
    text(20, 109, "CI test", weight=700, anchor="start")
    for col, dim in enumerate(DIMS):
        x = 227 + 170 * col
        text(x + 81, 92, f"d = {dim}", weight=700)
        for side, name in enumerate(("Cancel", "Reinforce")):
            text(x + 40 + side * 82, 114, name, 14, "#47637d")
    for i, (method, label) in enumerate(labels.items()):
        y = 124 + i * 36
        text(20, y + 22, label, anchor="start")
        for j, (dim, design) in enumerate(product(DIMS, SIGNS)):
            x = 227 + 170 * (j // 2) + 82 * (j % 2)
            p = cells[method, dim, design]
            fill, ink = value_color(p)
            box(x, y, 80, 32, fill)
            text(x + 40, y + 22, f"{p:.2%}", 16, ink, 600)
    text(20, height - 24, "Observed rejection", 15, "#47637d", anchor="start")
    for i, (label, fill, ink) in enumerate(CATEGORIES):
        x = 227 + 170 * i
        box(x, height - 45, 162, 31, fill)
        text(x + 81, height - 24, label, 15, ink)
    return "\n".join([*result, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="a new SVG file")
    parser.add_argument("--defaults", action="store_true", help="include the two additional default tests")
    args = parser.parse_args()
    with args.output.open("x") as f:
        more = RESULTS.parent / "sign-defaults/rates.csv" if args.defaults else None
        f.write(render(RESULTS / "rates.csv", more))
