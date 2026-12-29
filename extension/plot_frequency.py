"""Plot paired differences in adjacency F1 at fixed and training-selected thresholds."""
import argparse
import csv
from html import escape
import math
from pathlib import Path

from extension.frequency_scores import ALPHAS, OMEGAS
from extension.summarize_networks import require


def render(path):
    points = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            if r["metric"] != "adj_f1" or r["rule"] == "original":
                continue
            fixed = r["rule"] == "fixed"
            require((fixed and r["alpha_kci"] == r["alpha_gcm"]) or r["rule"] == "expanded", "unknown contrast")
            key = float(r["omega"]), float(r["alpha_kci"]) if fixed else None
            low, mid, high = (float(r[k]) for k in ("reselected_lo", "difference", "reselected_hi"))
            require(key not in points and -1 <= low <= high <= 1 and -1 <= mid <= 1, "invalid contrast")
            points[key] = low, mid, high
    levels = [*sorted(ALPHAS), None]
    require(set(points) == {(w, a) for w in OMEGAS for a in levels}, "missing comparison")
    first = min(-1, math.floor(10*min(min(t) for t in points.values())))
    last = max(1, math.ceil(10*max(max(t) for t in points.values())))
    step = math.ceil((last-first)/6)
    navy, muted = "#142F49", "#475F76"
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1160 436" role="img">',
           '<title>Empirical KCI minus kernel ridge GCM in mean adjacency F1</title>',
           '<desc>Paired bootstrap intervals for six thresholds and the training choice at each frequency.</desc>',
           '<rect width="1160" height="436" fill="white"/>',
           '<g font-family="Arial,Helvetica,sans-serif" font-variant-numeric="tabular-nums">']

    def text(x, y, label, size=16, color=navy, bold=400, align="start"):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                   f'font-weight="{bold}" fill="{color}">{escape(label)}</text>')

    def line(x, y, right, end, color, width=1):
        svg.append(f'<line x1="{x}" x2="{right}" y1="{y}" y2="{end}" stroke="{color}" '
                   f'stroke-width="{width}" stroke-linecap="round"/>')

    text(22, 32, "Adjacency F1 difference   /   empirical KCI minus kernel ridge GCM", 23, bold=700)
    text(22, 58, "48 evaluation graphs per panel   •   Positive values favor KCI. Negative values favor GCM.", 17, muted)
    text(22, 96, "PC threshold", 16, muted, 700)
    svg.append('<rect x="14" y="327" width="1130" height="41" fill="#EAF1F7" rx="4"/>')
    ys = [128, 162, 196, 230, 264, 298, 348]
    for y, a in zip(ys, levels, strict=True):
        text(22, y+6, f"α = {a:.2f}" if a else "Selected", 17, bold=400 if a else 700)
    for panel, w in enumerate(OMEGAS):
        start = 158 + 335*panel

        def x(value):
            return round(start + 235*(10*value-first)/(last-first), 2)

        text(start+117, 96, f"Frequency  ω = {w:.1f}", 18, navy, 700, "middle")
        for i in range(first, last+1):
            if i % step == 0:
                line(x(i/10), 112, x(i/10), 364, "#73899D" if i == 0 else "#D2DEE8", 1.8 if i == 0 else 1)
                text(x(i/10), 387, f"{i/10:.1f}", 14, muted, align="middle")
        for a, y in zip(levels, ys, strict=True):
            low, mid, high = points[w, a]
            color = "#006A81" if low > 0 else "#A43B13" if high < 0 else muted
            line(x(low), y, x(high), y, color, 3)
            for bound in (low, high):
                line(x(bound), y-4, x(bound), y+4, color, 2)
            svg.append(f'<circle cx="{x(mid)}" cy="{y}" r="5" fill="{color}"/>')
            text(start+307, y+6, f"{mid:+.3f}", 16, color, 700, "end")
    text(22, 421, "Pointwise 95% paired intervals. The selected row repeats training on resampled graphs for each method.", 16, muted)
    return "\n".join([*svg, "</g></svg>", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x") as stream:
        stream.write(render(args.input))
