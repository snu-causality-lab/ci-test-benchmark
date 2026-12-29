"""A paired heat map of native Type I error, with no tuning on the plotted observations."""
import argparse
import csv
from html import escape
import json
from pathlib import Path

from extension.challenge import ROOT, check
from extension.kci_dimension import digest

DIMENSIONS = (20, 50, 100)
ARMS = ("cancellation", "reinforcement")
ROWS = (
    ("sign-dimensions", "fisher_all", "Fisher Z", "All covariates"),
    ("paired-grid", "gcm_krr_0.001", "Kernel ridge GCM", "Penalty .001"),
    ("paired-grid", "gcm_krr_0.01", "Kernel ridge GCM", "Penalty .01"),
    ("paired-grid/cv", "cv", "Kernel ridge GCM", "5-fold CV"),
    ("paired-grid", "cl_empirical", "KCI", "Empirical widths"),
    ("paired-grid", "rcot_25", "RCoT", "25 features"),
    ("paired-grid", "rcot_100", "RCoT", "100 features"),
    ("sign-defaults", "ffci_tetrad", "Tetrad FFCI", "Continuous"),
)


def load():
    values = {}
    for panel in sorted({r[0] for r in ROWS}):
        folder = ROOT / "results" / panel
        path = folder / "rates.csv"
        receipt = json.loads((folder / "summary.json").read_bytes())
        check(digest(path) == receipt["tables"]["rates.csv"], "unverified rates")
        with path.open(newline="") as f:
            for r in csv.DictReader(f):
                key = panel, r.get("method", "cv"), int(r["dz"]), r["design"]
                if key[2] not in DIMENSIONS or key[:2] not in {u[:2] for u in ROWS}:
                    continue
                value = int(r["rejections"])
                check(r["scheduled"] == r["completed"] == "2000" and value / 2000 == float(r["rate"])
                      and 0 <= value <= 2000 and key not in values, "incomplete or duplicated result")
                values[key] = value
    check(len(values) == len(ROWS)*6, "missing cells")
    return [[values[p, m, d, s] for d in DIMENSIONS for s in ARMS] for p, m, *_ in ROWS]


def color(rejected):
    # A fixed linear scale with knots close to the nominal level.
    knots = [(0, "d6e6fc"), (100, "f4f7fa"), (200, "fbe3bd"), (500, "f6ab72"),
             (1000, "c45035"), (1600, "822844"), (2000, "591833")]
    check(0 <= rejected <= 2000, "invalid count")
    for (x, a), (y, b) in zip(knots, knots[1:]):
        if rejected <= y:
            t = (rejected-x)/(y-x)
            channels = [round(int(a[i:i+2], 16)*(1-t) + int(b[i:i+2], 16)*t) for i in (0, 2, 4)]
            luminance = sum(w*(c/255)**2.2 for w, c in zip((.2126, .7152, .0722), channels))
            return "#" + bytes(channels).hex(), "#111d2a" if luminance > .193 else "white"


def render():
    data = load()
    navy, grey = "#142f49", "#435d72"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1140 520" role="img">',
           '<title>Rejection under two linear Gaussian nulls</title>',
           '<rect width="1140" height="520" fill="white"/>',
           '<g font-family="Arial,Helvetica,sans-serif" font-variant-numeric="tabular-nums">']

    def label(x, y, title, size=17, fill=navy, weight=400, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{fill}">{escape(title)}</text>')

    label(18, 30, "Type I error at nominal 5%", 24, weight=700)
    label(1120, 30, "2,000 paired draws per comparison   /   n = 256", 18, grey, anchor="end")
    label(18, 96, "Test", 18, weight=700)
    label(206, 96, "Setting", 18, weight=700)
    for i, d in enumerate(DIMENSIONS):
        start = 380 + i*252
        label(start+118, 67, f"{d} covariates", 19, navy, 700, "middle")
        for j, t in enumerate(("Cancel", "Reinforce")):
            label(start+58+120*j, 96, t, 17, grey, 400, "middle")
    for i, ((_, _, test, setting), vals) in enumerate(zip(ROWS, data, strict=True)):
        y = 110 + i*44
        label(18, y+27, test, 18, weight=700)
        label(206, y+27, setting, 17, grey)
        for j, k in enumerate(vals):
            x = 380 + j//2*252 + j%2*120
            bg, ink = color(k)
            svg.append(f'<rect x="{x}" y="{y}" width="116" height="40" rx="4" fill="{bg}"/>')
            label(x+58, y+27, f"{k/20:.2f}%", 19, ink, 700, "middle")
    label(18, 496, "Rejection rate", 17, grey)
    for i, level in enumerate((0, 5, 10, 25, 50, 80, 100)):
        x = 170+100*i
        svg.append(f'<rect x="{x}" y="480" width="27" height="20" rx="3" fill="{color(level*20)[0]}"/>')
        label(x+34, 496, f"{level}%", 16, grey)
    svg.append('</g></svg>')
    return "\n".join(svg)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    with parser.parse_args().output.open("x") as f:
        f.write(render())
