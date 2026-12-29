"""Summarize the four-setting experiments separately from narrower comparisons."""
import argparse
import csv
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path

from extension.challenge import ROOT, check

GRID = {
    "rcot": ("rcot", "RCoT", "Z features"),
    "rcit": ("rcit", "RCIT", "Z features"),
    "gcm_krr": ("gcm", "GCM, kernel ridge", "Penalty"),
    "crt_local_kde": ("crt", "CRT, local KDE", "Neighbor exponent"),
    "kci": ("kci", "KCI", "Bandwidth rule"),
}
LIMITED = {
    "g2": "Chi-square versus within-stratum permutation reference. The permutation count stayed fixed.",
    "ffci": "Ridge multiplier and slopes on mixed data. A separate continuous study permuted Z at a fixed seed.",
    "splitkci": "199 versus 1,999 wild draws with the same half split.",
    "mxm": "Raised a weight limit on one failed fit. This checks completion alone.",
}
OUT = ROOT / "results/sensitivity/coverage.md"


def evidence():
    base = ROOT / "results/budget-scale"
    receipt = json.loads((base / "summary.json").read_bytes())
    spec = ROOT / "suites/budget-scale.json"
    source = base / "rates.csv"
    check(sha256(spec.read_bytes()).hexdigest() == receipt["source"]["suites/budget-scale.json"]
          and sha256(source.read_bytes()).hexdigest() == receipt["tables"]["rates.csv"], "changed grid inputs")
    plan = json.loads(spec.read_bytes())
    cases = [r["family"] for r in plan["evaluation"]]
    check(cases == ["heteroskedastic", "nonlinear_holdout", "gaussian_copula", "tail_coupling"]
          and set(plan["grid"]) == set(GRID) and plan["n"] == 160 and plan["alpha"] == .05, "changed grid")
    cells = {}
    with source.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["stage"] != "evaluation" or r["split"] != "null" or r["mode"] != "native":
                continue
            key = r["method"], r["case"], r["setting"]
            value = int(r["rejected"])
            check(key not in cells and r["completed"] == r["attempted"] == "160" and 0 <= value <= 160
                  and float(r["rate"]) == value/160, "ambiguous or incomplete rate")
            cells[key] = value
    check(len(cells) == 80, "incomplete grid")
    return cases, plan["grid"], cells


def percent(count):
    value = (Decimal(count) * 100 / 160).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    return f"{value}%"


def profile_link(slug, title):
    return f"[{title}](../../docs/ci-tests/{slug}.md)"


def render():
    cases, grid, cells = evidence()
    guide = json.loads((ROOT / "docs/ci-tests/profiles.json").read_bytes())["families"]
    profiles = {r["slug"]: r for r in guide}
    swept = {slug for slug, *_ in GRID.values()}
    plain = {s for s, r in profiles.items() if r["sensitivity"] == "No tuning"}
    fixed = {s for s, r in profiles.items() if r["sensitivity"] == "Unmeasured"}
    check(len(profiles) == len(guide) == len(swept | plain | fixed | set(LIMITED)) == 25
          and set(profiles) == swept | plain | fixed | set(LIMITED)
          and len(fixed) == 13 and len(plain) == 3, "review coverage categories")
    text = ["""# Which CI test settings have we varied?

The [25 method pages](../../docs/ci-tests/README.md#compare-configurations) cover 38 configurations. **Five methods share a four-setting study.** Four other pages describe narrower checks. Thirteen have no controlled comparison of tuning choices here. Three use a fixed procedure with no user tuning in this benchmark. Some studies cover only one implementation on a page.

The [shared-parent experiment](../shared-parent/README.md) repeats all five grids with a common nonlinear cause. It uses separate null splits for calibration and evaluation and reports power against positive and negative conditional correlations. The [direct-effect comparison](../shared-parent/direct/README.md) changes the dependence between X and Y on the same draws. For graph search, compare [ten configurations](../frequency/settings/README.md) and [new graphs with monotone effects](../frequency/monotone/README.md).

## The same four designs

Each cell shows the lowest and highest observed **native Type I error** across four settings of the same method. The nominal level was 5%. All 20 configurations used the same 160 null datasets per column, each with 160 observations. The extremes were selected after seeing the rates. Small differences may reflect Monte Carlo variation. These descriptive ranges exclude sampling uncertainty. We round percentages to two decimal places, with ties rounded up.

| Method | Heteroskedastic | Nonlinear | Copula | Tails |
| --- | ---: | ---: | ---: | ---: |"""]
    rows = []
    for method, (slug, name, knob) in GRID.items():
        settings = list(map(str, grid[method]))
        check(len(set(settings)) == len(settings) == 4, "inconsistent candidates")
        bounds = []
        for case in cases:
            counts = [cells[method, case, s] for s in settings]
            bounds.append(f"{percent(min(counts))}–{percent(max(counts))}")
        text.append("| " + " | ".join([profile_link(slug, name), *bounds]) + " |")
        rows.append(f"| {name} | {knob} | " + " | ".join(settings) + " |")
    text.extend(["""
[Every rate, interval, power and cost](../budget-scale/rates.csv) · [Selection on separate development data](../budget-scale/README.md) · [Mechanisms and settings](../../suites/budget-scale.json)

## How to read the four settings

The first setting is the default for this experiment. For each row below, read the next table in the same setting order.

| Method | What varies | Default | 2 | 3 | 4 |
| --- | --- | ---: | ---: | ---: | ---: |""", *rows, """
The local CRT uses `max(2, ceil(training_size ** exponent))` neighbors. KCI uses empirical widths or the median rule for all kernels, the joint and Y kernels alone, or the Z kernel alone.

### Native null rejection on the transformed copula

| Method | Default | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: |"""])
    for method, (_, name, _) in GRID.items():
        values = [percent(cells[method, "gaussian_copula", str(s)]) for s in grid[method]]
        text.append("| " + " | ".join([name, *values]) + " |")
    text.append("""
At n = 160, RCIT and RCoT with 200 conditioning features each rejected all 160 null datasets. The experiment keeps the Python implementation fixed. It does not isolate the source of overrejection. The [comparison at n = 1,000](README.md#random-features-at-1000-observations) also tested the authors’ R code with 25 and 100 features.

A near-5% entry on this design gives no guarantee for another mechanism. Compare [calibrated power and the authors’ R implementations](README.md), [paired GCM and RCoT at two sample sizes](../paired-grid/size/README.md) and [regression model selection](../paired-grid/model/README.md). KCI also has a [40-setting experiment](../kci-dimension/README.md). Its broader coverage gives more opportunities to find extreme results.

## Narrower comparisons

| Method | What changed |
| --- | --- |""")
    for slug, scope in LIMITED.items():
        text.append(f"| {profile_link(slug, profiles[slug]['title'])} | {scope} |")
    text.append("""
## Settings without a controlled comparison

Each row describes the configuration we ran. A package can choose settings internally even if the benchmark never varies the rule. Absence of a sweep leaves sensitivity unknown.

| Method | Recorded settings |
| --- | --- |""")
    for slug in sorted(fixed):
        r = profiles[slug]
        text.append(f"| {profile_link(slug, r['title'])} | {r['settings']} |")
    text.append("\n## No tuning in the registered procedure\n")
    text.append(" · ".join(profile_link(s, profiles[s]["title"]) for s in sorted(plain)))
    text.append("""
These procedures still have assumptions and implementation choices. In graph discovery, the search threshold, conditioning order and stopping rules also affect results. Those choices are separate from fitting a CI test.

[Regenerate this page](../../extension/tuning_coverage.py) with `python -m extension.tuning_coverage NEW_FILE.md`.""")
    return "\n".join(text) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    with parser.parse_args().output.open("x") as f:
        f.write(render())
