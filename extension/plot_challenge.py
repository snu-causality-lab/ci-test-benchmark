"""Render the continuous challenge's native Type I error as a compact SVG."""

import argparse
import csv
from html import escape
from itertools import product
from pathlib import Path


FAMILIES = {"linear": "Linear Gaussian", "curved": "Curved means"}
DIMENSIONS = (2, 20, 50, 100)
METHODS = {
    "fisher_z": "Fisher Z",
    "gcm_linear": "GCM (OLS)",
    "gcm_krr": "GCM (KRR)",
    "rcot_causal_learn": "RCoT (causal-learn)",
    "kci_rbf_median": "KCI (RBF median)",
}

# Keep the nominal band neutral. Use a cool color for underrejection and
# progressively deeper warm colors for overrejection, with printed rates.
CATEGORIES = (
    ("<2.5%", "#dceaf9", "#15456b"),
    ("2.5–7.5%", "#f2f4f7", "#172435"),
    (">7.5–25%", "#fce9bf", "#5e3c12"),
    (">25–50%", "#ffcfac", "#642b17"),
    (">50%", "#a23e18", "#ffffff"),
)


def value_color(rate):
    for i, matches in enumerate((rate < .025, rate <= .075, rate <= .25, rate <= .50, True)):
        if matches:
            return CATEGORIES[i][1:]


def read_cells(path):
    cells = {}
    with path.open(newline="") as source:
        for row in csv.DictReader(source):
            fam, dim, method = row["family"], int(row["dz"]), row["method"]
            if (fam not in FAMILIES or dim not in DIMENSIONS or method not in METHODS
                    or row["n"] != "256" or row["split"] != "null"):
                continue
            key = fam, dim, method
            rate = float(row["native_rate"])
            if key in cells or not 0 <= rate <= 1 or row["completed"] != row["scheduled"]:
                raise ValueError(f"Duplicate, invalid, or incomplete cell: {key}")
            cells[key] = rate
    if set(cells) != set(product(FAMILIES, DIMENSIONS, METHODS)):
        raise ValueError("The 40 continuous null comparisons are required")
    return cells


def render(values):
    width, height = 802, 350
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Native Type I error as conditioning dimension grows</title>',
        '<desc id="desc">Two tables show Type I error among 240 evaluation nulls at nominal 5%. '
        'Rows identify five methods. Columns give 2, 20, 50, or 100 conditioning variables '
        'with 256 observations. Each cell states the rejection percentage.</desc>',
        '<rect width="100%" height="100%" fill="#fff"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]

    def label(x, y, text, size=14, *, color="#18263a", bold=False, middle=False):
        align = ' text-anchor="middle"' if middle else ""
        weight = ' font-weight="700"' if bold else ""
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}"'
                     f'{align}{weight}>{escape(text)}</text>')

    def box(x, y, w, h, color, *, rounding=4):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rounding}" fill="{color}"/>')

    label(24, 34, "Native Type I error by conditioning dimension", 24, bold=True)
    label(24, 59, "Nominal 5%  ·  256 observations  ·  240 evaluation nulls per cell",
          color="#42556c")
    label(24, 119, "CI test", bold=True)
    for method_index, name in enumerate(METHODS.values()):
        label(24, 149 + 32 * method_index, name, 13)
    for group, (family, name) in enumerate(FAMILIES.items()):
        left = 168 + 313 * group
        label(left + 148, 91, name, 17, bold=True, middle=True)
        for column, dim in enumerate(DIMENSIONS):
            x = left + 75 * column
            label(x + 35, 119, str(dim), bold=True, middle=True)
            for row, method in enumerate(METHODS):
                y = 129 + 32 * row
                rate = values[family, dim, method]
                fill, ink = value_color(rate)
                box(x, y, 70, 28, fill)
                label(x + 35, y + 19, f"{100 * rate:.1f}%", color=ink, bold=True, middle=True)

    label(24, 316, "Observed rate", 13, color="#42556c", bold=True)
    for index, (description, color, _) in enumerate(CATEGORIES):
        x = 127 + 118 * index
        box(x, 303, 17, 17, color, rounding=3)
        label(x + 24, 316, description, 13)
    label(24, 337, "The color bands describe point estimates.", 12, color="#42556c")
    parts.extend(("</g>", "</svg>"))
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rates", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.write_text(render(read_cells(args.rates)), encoding="utf-8")
