"""Display matched KCI results and development choices without optimizing on the test cases."""

import argparse
import csv
from html import escape
from pathlib import Path

from extension.kci_dimension import PLAN
from extension.plot_challenge import CATEGORIES, value_color


def read_rates(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    data = {(row["method"], int(row["case"]), row["split"]): row for row in rows}
    expected = {(method, i, split) for method in PLAN["methods"] for i in PLAN["cases"]
                for split in ("null", "local_1.5", "local_3", "localized")}
    if set(data) != expected or len(data) != len(rows):
        raise ValueError("incomplete or duplicate plot data")
    return data


def display(method):
    settings = PLAN["grid"][method]
    names = {"median": "Median", "wide": "Z ×2", "narrow": "Z ×0.5", "broad": "Z ×4",
             "balanced": "Balanced", "balanced_wide": "Balanced + Z ×2"}
    if settings["mode"] == "causal-learn":
        rule = dict(empirical="Empirical", median="Median", median_xy="Median XY", median_z="Median Z")
        return "CL " + rule[settings["rule"]], "0.001", "Gamma"
    return names[settings["rule"]], str(settings["ridge"]), settings["mode"].capitalize()


def make_plot(data, size):
    title = "KCI   /   Native Type I error" if size else "KCI   /   Power after null calibration"
    height = 1210
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="932" height="{height}" '
             f'viewBox="0 0 932 {height}" role="img" aria-labelledby="title desc">',
             f'<title id="title">{title}</title>',
             '<desc id="desc">Forty KCI configurations in linear and curved mean models with '
             '2, 20, 50 and 100 conditioning variables. Outlines mark development selections.</desc>',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<g font-family="Arial, Helvetica, sans-serif" fill="#152a42">']

    def label(x, y, text, fs=14, ink="#152a42", bold=False, center=False):
        styles = ' font-weight="bold"' if bold else ''
        if center:
            styles += ' text-anchor="middle"'
        parts.append(f'<text x="{x}" y="{y}" font-size="{fs}" fill="{ink}"{styles}>{escape(text)}</text>')

    def rect(x, y, w, h, color, selected=False):
        stroke = ' stroke="#132e58" stroke-width="2.5"' if selected else ''
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}"{stroke}/>')

    label(22, 34, title, 24, bold=True)
    note = ("Nominal level 5%    /    240 null draws per cell    /    n = 256" if size else
            "Local correlation 3/√n    /    240 alternative draws and 240 reference nulls    /    n = 256")
    label(23, 58, note, 15, "#415671")
    for j, name in enumerate(("Linear Gaussian", "Curved means")):
        label(480 + j*286, 91, name, 17, bold=True, center=True)
    for x, name in ((22, "Width rule"), (170, "Ridge"), (239, "Null")):
        label(x, 117, name, bold=True)
    for i in range(8):
        label(381 + (i % 4)*66 + (i//4)*286, 117, str((2, 20, 50, 100)[i % 4]), bold=True, center=True)
    for row, method in enumerate(PLAN["methods"]):
        y = 127 + row*24 + (row//6)*6
        name, ridge, null = display(method)
        if row % 6 == 0:
            rect(17, y-4, 892, 1, "#cbd5df")
        label(22, y+16, name, 14, bold=(row % 6 == 0 or row >= 36))
        label(171, y+16, ridge)
        label(239, y+16, null)
        for i in range(8):
            x = 350 + (i % 4)*66 + (i//4)*286
            cell = data[method, i, "null" if size else "local_3"]
            rate = cell["native_rate" if size else "rank_rate"]
            selected = cell["chosen"] == "True"
            if not rate or cell["scheduled"] != cell["completed"]:
                fill, ink, text = "#e1e6ec", "#415671", "—"
            else:
                v = float(rate)
                text = f"{100*v:.1f}"
                if size:
                    fill, ink = value_color(v)
                elif cell["rank_eligible"] != "True":
                    fill, ink, text = "#e6e9ef", "#536173", text + "*"
                else:
                    fill = ("#f0f8f7", "#c6e7e3", "#85c9c3", "#247976", "#134d51")[min(4, int(v*5))]
                    ink = "#133f40" if v < .6 else "#ffffff"
            rect(x, y, 62, 21, fill, selected)
            label(x+31, y+15, text, 13, ink, bold=selected, center=True)

    if size:
        for j, (name, fill, _) in enumerate(CATEGORIES):
            x = 22 + 146*j
            rect(x, 1135, 19, 16, fill)
            label(x+26, 1148, name, 13)
    else:
        label(22, 1148, "Darker teal indicates higher power. Grey cells (*) have calibrated null rates outside 2.5–7.5%.")
    label(22, 1172, "Values are percentages. Outlines mark the development choice, including any fallback. CL = causal-learn.")
    label(22, 1194, "Columns give the number of conditioning variables. The two active variables stay fixed as dimension increases.")
    return "\n".join(parts + ["</g>", "</svg>", ""])


def render(source, output):
    data = read_rates(source)
    output.mkdir(exist_ok=True, parents=True)
    for size, name in ((True, "size"), (False, "power")):
        with (output / f"{name}.svg").open("x") as f:
            f.write(make_plot(data, size))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rates", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.rates, args.output)
