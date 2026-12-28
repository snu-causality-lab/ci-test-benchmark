"""Show CI-null rejection and the paired effect of reversing the second loading."""

import argparse
import csv
from html import escape
from pathlib import Path

from extension.plot_challenge import CATEGORIES, value_color

LABELS = {
    "base": "Median RBF, λ = 0.001",
    "balanced_1_gamma": "Balanced, λ = 1",
    "wide_0.1_gamma": "Z width ×2, λ = 0.1",
    "balanced_wide_1_gamma": "Balanced + Z width ×2, λ = 1",
    "cl_median_xy": "Causal-learn, median XY",
    "fisher_none": "Fisher Z, no conditioning",
    "fisher_active": "Fisher Z, two known causes",
    "fisher_all": "Fisher Z, all 100 covariates",
}


def render(directory):
    rates, changes = {}, {}
    with (directory / "controls.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            if row["split"] != "null":
                continue
            key = row["method"], row["design"]
            if key in rates or row["scheduled"] != row["completed"]:
                raise ValueError("Duplicate or incomplete control")
            rates[key] = float(row["rate"])
    with (directory / "contrasts.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            if (row["left_case"], row["right_case"], row["split"]) == ("1", "0", "null"):
                m = row["left_method"]
                difference = rates[m, "reinforcement"] - rates[m, "cancellation"]
                if m in changes or m != row["right_method"] or abs(float(row["diff"]) - difference) > 1e-12:
                    raise ValueError("Inconsistent sign contrast")
                changes[m] = tuple(float(row[k])*100 for k in ("diff", "diff_lo", "diff_hi"))
    if len(rates) != 3 * len(LABELS) or changes.keys() != LABELS.keys():
        raise ValueError("Incomplete results")

    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 940 466" '
             'width="940" height="466" role="img" aria-labelledby="title desc">',
             '<title id="title">Rejection under conditional independence</title>',
             '<desc id="desc">Each row shows two paired linear rates, their difference with a pointwise '
             '95% interval and a separate curved design. Full numerical tables follow the figure.</desc>',
             '<rect width="940" height="466" fill="white"/>',
             '<g font-family="Arial, Helvetica, sans-serif">']

    def label(x, y, text, size=16, color="#162d43", bold=False, anchor="middle"):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                     f'font-weight="{700 if bold else 400}" fill="{color}">{escape(text)}</text>')

    def box(x, y, w, h, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{color}"/>')

    label(18, 31, "Rejection under conditional independence", 23, bold=True, anchor="start")
    label(18, 55, "Nominal 5%   /   2,000 draws per design   /   256 observations   /   100 covariates",
          15, "#456079", anchor="start")
    label(18, 96, "KCI setting or control", bold=True, anchor="start")
    for x, head, sub in [(349, "Cancellation", "Linear"), (483, "Reinforcement", "Linear"),
                         (667, "Change in points", "Paired 95% interval"), (850, "Curved", "Separate draws")]:
        label(x, 86, head, bold=True)
        label(x, 105, sub, 14, "#456079")
    for i, (m, title) in enumerate(LABELS.items()):
        y = 114 + 36*i + 10*(i >= 5)
        if i == 5:
            box(18, y-8, 902, 1, "#b8c9da")
        label(18, y+22, title, anchor="start")
        for x, design in ((349, "cancellation"), (483, "reinforcement"), (850, "curved")):
            rate = rates[m, design]
            shade, ink = value_color(rate)
            box(x-65, y, 130, 33, shade)
            label(x, y+22, f"{rate:.2%}", 16, ink, True)
        d, lo, hi = changes[m]
        label(667, y+22, f"{d:+.2f}   [{lo:.2f}, {hi:.2f}]" if d or lo or hi else "0.00   [0.00, 0.00]", 15)
    for j, (key, bg, fg) in enumerate(CATEGORIES):
        box(18+j*125, 426, 119, 26, bg)
        label(77+j*125, 444, key, 14, fg)
    label(780, 444, "Colors show rejection rates", 14, "#456079")
    return "\n".join([*parts, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render(args.directory), encoding="utf-8")
