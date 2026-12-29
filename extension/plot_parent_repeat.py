"""Draw both sets of four paired GCM minus KCI power differences."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]/"results/shared-parent"
LABELS = {
    ("correlation", "positive"): "Correlation +.20",
    ("correlation", "negative"): "Correlation −.20",
    ("direct", "positive"): "Direct effect +.55",
    ("direct", "negative"): "Direct effect −.55",
}


def values(folder):
    path = ROOT/folder/"contrasts.csv"
    record = json.loads(path.with_name("summary.json").read_bytes())
    if sha256(path.read_bytes()).hexdigest() != record["tables"][path.name]:
        raise ValueError("changed contrast table")
    out = {}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["rule"] != "matched" or r["mechanism"] == "null":
                continue
            key = r["mechanism"], r["split"]
            if key in out or (r["left"], r["right"]) != ("gcm_krr_0.0001", "kci_median"):
                raise ValueError("unmatched comparison")
            out[key] = tuple(100*float(r[k]) for k in ("simultaneous_lo", "diff", "simultaneous_hi"))
    if out.keys() != LABELS.keys():
        raise ValueError("incomplete comparison")
    return out


def render():
    fig = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1030 400" role="img">',
           '<title>Calibrated power difference in percentage points, kernel ridge GCM .0001 minus median KCI</title>',
           '<desc>In both studies GCM led for both correlations and KCI led for both direct effects.</desc>',
           '<rect width="1030" height="400" fill="white"/>',
           '<g font-family="Arial,Helvetica,sans-serif" font-variant-numeric="tabular-nums">']
    navy, teal, muted = "#17344c", "#006d73", "#60748e"

    def label(x, y, title, size=17, color=navy, anchor="start", weight=400):
        fig.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                   f'font-weight="{weight}">{escape(title)}</text>')

    def x(v):
        return round(680+7.5*v, 2)

    label(22, 34, "Calibrated power difference", 25, weight=700)
    label(22, 62, "Kernel ridge GCM .0001 minus median KCI, percentage points", 18)
    label(230, 100, "← Higher power for KCI", 17, weight=700)
    label(905, 100, "Higher power for GCM →", 17, anchor="end", weight=700)
    fig.append('<rect x="8" y="222" width="1014" height="110" fill="#f2f6f9" rx="6"/>')
    for tick in range(-60, 31, 10):
        color = navy if tick == 0 else "#d9e2ec"
        fig.append(f'<path d="M{x(tick)} 111v221" stroke="{color}" stroke-width="{2 if tick == 0 else 1}"/>')
        label(x(tick), 353, str(tick).replace("-", "−"), 16, anchor="middle")
    for j, (name, title, color) in enumerate((("direct", "Original", muted), ("repeat", "Fresh samples", teal))):
        data = values(name)
        for i, key in enumerate(LABELS):
            if j == 0:
                label(22, 145+55*i, LABELS[key], 19, weight=600)
            y = 129+55*i+21*j
            lo, v, hi = data[key]
            if not -60 <= lo <= v <= hi <= 30:
                raise ValueError("interval outside plot")
            fig.append(f'<path d="M{x(lo)} {y}H{x(hi)}" stroke="{color}" stroke-width="3"/>')
            for a in (lo, hi):
                fig.append(f'<path d="M{x(a)} {y-5}v10" stroke="{color}" stroke-width="2"/>')
            label(993, y+6, f"{v:+.1f}".replace("-", "−"), 17, color, "end", 700 if j else 400)
            for px, py in [(x(v), y)] + ([(692+128*j, 32)] if i == 0 else []):
                if j:
                    fig.append(f'<circle cx="{px}" cy="{py}" r="6" fill="{color}"/>')
                else:
                    fig.append(f'<rect x="{px-5}" y="{py-5}" width="10" height="10" fill="white" '
                               f'stroke="{color}" stroke-width="3"/>')
        label(707+128*j, 38, title, 18, color, weight=600)
    label(22, 385, "Approximate simultaneous 95% intervals for four contrasts within each study. Original setting selection was retrospective.", 16)
    return "\n".join(fig+["</g>", "</svg>", ""])


if __name__ == "__main__":
    with (ROOT/"repeat/power.svg").open("x") as f:
        f.write(render())
