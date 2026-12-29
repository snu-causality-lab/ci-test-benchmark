"""Render all typed CI comparisons in the order of the frozen schedule."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "suites/typed-mixed-accuracy.json"
STUDY = ROOT / "results/typed-mixed"
METRICS = STUDY / "accuracy/metrics.csv"
PAGE = METRICS.with_name("README.md")

# Short labels and the corresponding method pages.
METHODS = {
    "mxm_mm": ("MXM MM", "mxm"),
    "dg_lrt_tetrad": ("DG LRT", "dg-lrt"),
    "bf_lrt_tetrad": ("Basis LRT (order 2)", "bf-lrt"),
    "mrcit_author": ("MRCIT", "mrcit"),
    "ffci_tetrad": ("FFCI", "ffci"),
    "gfcm_author": ("GFCM", "gfcm"),
    "kci_rbf_delta": ("RBF × equality KCI", "kci"),
    "fisher_z": ("Fisher Z", "fisher-z"),
    "kci_rbf_median": ("Dense median KCI", "kci"),
    "g2_stratified_asymptotic": ("Asymptotic G²", "g2"),
    "g2_stratified_perm": ("Permutation G²", "g2"),
    "mixcit_analytic": ("MixCIT analytic", "mixcit"),
    "crt_oracle": ("Oracle CRT", "crt"),
    "cmiknn_mixed": ("CMIknnMixed", "cmiknnmixed"),
}
SCENARIOS = {
    "typed-gaussian": ("Continuous Gaussian", "All four variables are continuous."),
    "typed-discrete": ("Binary data", "All four variables are binary. The two covariates define four strata."),
    "typed-cont-nominal": (
        "Continuous and nominal endpoints",
        "X is continuous and Y has three levels. The magnitude of the X residual changes the response "
        "probabilities. Z contains one continuous and one nominal covariate.",
    ),
    "typed-cont-nominal-rare": (
        "Rare categories in Z",
        "The nominal covariate now has probabilities 0.90, 0.08 and 0.02. The sample size also changes.",
    ),
    "typed-nominal-nominal": (
        "Nominal endpoints",
        "X and Y each have three levels. X changes the response probabilities of Y. "
        "Z contains one continuous and one nominal covariate.",
    ),
    "typed-cont-ordinal": (
        "Continuous and ordinal endpoints",
        "X is continuous and Y is ordinal. The alternative changes the scale of the latent response "
        "before thresholding. Z contains one continuous and one nominal covariate.",
    ),
    "typed-sawtooth": (
        "Continuous endpoints with mixed conditioning",
        "The sawtooth design has continuous endpoints and one continuous and one nominal covariate.",
    ),
}

HEADER = """| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |"""

FOOTER = """## Interpretation and reproduction

The [mixed-data replays](../../mixed-replay/README.md) examine the sawtooth design and its oracle calibration experiment. The [binary-strata comparison](../../extension-categorical/accuracy/README.md) covers dense and sparse conditioning strata.

[Paired differences](paired-differences.csv) · [Paired bootstrap intervals](paired-bootstrap.csv) · [Null calibration diagnostics](calibration.csv) · [Summary verification](../accuracy-verification.json) · [Input hash verification](../accuracy-splits.json) · [Typed comparison](../README.md)

Run `python -m extension.typed_tables --check` from the repository root to verify this page against the frozen schedule and results.
"""


def render_cases(plan, rows):
    counts = plan["replicates"]
    index = {}
    for r in rows:
        key = r["case"], r["method"], r["calibration"], r["split"]
        if key in index:
            raise ValueError(f"Duplicate estimate for {key}")
        index[key] = r

    sections = []
    for case in plan["cases"]:
        name = case["id"]
        title, description = SCENARIOS[name]
        level = "###" if name == "typed-cont-nominal-rare" else "##"
        (alternative, strength), = case["alternatives"]
        sections.append(f"{level} {title}\n\n{description} "
                        f"Each draw has {case['n']:,} observations and {case['dz']} conditioning variables. "
                        f"The alternative is `{alternative}` with strength {strength:g}.")
        table = [HEADER]
        for method in case["methods"]:
            label, slug = METHODS[method]
            link = f"[{label}](../../../docs/ci-tests/{slug}.md#{method.replace('_', '-')})"
            cells = [link]
            prefix = name, method
            refs = int(index.get((*prefix, "nominal", "null"), {}).get("reference_completed", -1))
            if not 0 <= refs <= counts["reference"]:
                raise ValueError(f"Missing estimate or invalid reference count for {prefix}")
            completed = {}
            for rule in ("nominal", "matched"):
                if rule == "matched" and refs < counts["reference"]:
                    cells.extend(("—", "—"))
                    continue
                for split, alt, value in (("null", "null", 0.0), ("alternative", alternative, strength)):
                    key = (*prefix, rule, split)
                    row = index.pop(key, None)
                    if (not row or row["alternative"] != alt or float(row["strength"]) != value
                            or int(row["reference_completed"]) != refs or int(row["attempted"]) != counts[split]):
                        raise ValueError(f"Missing or inconsistent estimate for {key}")
                    ok, rejected = int(row["completed"]), int(row["rejected"])
                    if (not 0 <= rejected <= ok <= counts[split] or ok != completed.setdefault(split, ok)
                            or not ok or float(row["rejection_rate"]) != rejected / ok):
                        raise ValueError(f"Inconsistent rejections or denominators for {key}")
                    cells.append(f"{rejected / ok:.1%}<br>{rejected}/{ok}")
            done = sum(completed.values())
            total = counts["null"] + counts["alternative"]
            completion = f"{done}/{total}" if done == total else f"**{done}/{total}**"
            if refs < counts["reference"]:
                completion += f"<br>{refs}/{counts['reference']} ref."
            table.append("| " + " | ".join([*cells, completion]) + " |")
        sections.append("\n".join(table))
    if index:
        raise ValueError(f"Unexpected estimate for {next(iter(index))}")
    return "\n\n".join(sections)


def render():
    receipt = json.loads((STUDY / "accuracy-verification.json").read_bytes())
    manifest, metrics = SUITE.read_bytes(), METRICS.read_bytes()
    if (receipt["selected_shards"] is not None
            or hashlib.sha256(manifest).hexdigest() != receipt["suite_sha256"]
            or hashlib.sha256(metrics).hexdigest() != receipt["summary_sha256"]["metrics.csv"]):
        raise ValueError("The typed schedule or results differ from the verified study")
    plan = json.loads(manifest)
    counts = plan["replicates"]
    menu = []
    for case in plan["cases"]:
        title = SCENARIOS[case["id"]][0]
        menu.append(f"[{title}](#{title.lower().replace(' ', '-')})")
    intro = f"""# Type I error and power by input type

{" · ".join(menu)}

Each table lists every scheduled configuration in [design order](../../../suites/typed-mixed-accuracy.json). Compare Type I error against 5% before comparing power. The **oracle CRT** uses the true conditional distribution of X given Z.

Each rate shows rejections over completed calls. **Completed** counts evaluation calls across {counts['null']} null and {counts['alternative']} alternative draws. Bold counts flag missing answers. [Full results with Wilson intervals and bounds for missing answers](metrics.csv)

**Native** uses each test's own p-values. **Calibrated** uses the same evaluation draws after calibration on {counts['reference']} independent reference nulls. A dash means the reference set was incomplete. In those rows the final column also gives the reference completion count.
"""
    rows = csv.DictReader(io.StringIO(metrics.decode()))
    body = render_cases(plan, (r for r in rows if float(r["alpha"]) == .05))
    return f"{intro}\n{body}\n\n{FOOTER}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="new Markdown file")
    parser.add_argument("--check", action="store_true", help="verify the published page")
    args = parser.parse_args(argv)
    if args.check == (args.output is not None):
        parser.error("Specify a new filename or --check")
    data = render().encode()
    if args.check:
        if PAGE.read_bytes() != data:
            raise ValueError("Published typed tables differ from the verified results")
    else:
        with args.output.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    main()
