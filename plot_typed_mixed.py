"""Render the verified typed comparison by query type and test construction."""

import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, TwoSlopeNorm
from matplotlib.ticker import PercentFormatter

from plot_extension import _panel, _verified_metrics
from plot_holdout import _matrix


ROOT = Path(__file__).resolve().parent
METHOD_GROUPS = {
    "Parametric models": {
        "fisher_z": "Fisher Z", "dg_lrt_tetrad": "DG-LRT", "bf_lrt_tetrad": "Basis LRT (order 2)", "mxm_mm": "MXM MM",
    },
    "Contingency tables": {
        "g2_stratified_asymptotic": "G² χ²", "g2_stratified_perm": "G² permutation",
    },
    "Kernels and features": {
        "kci_rbf_median": "Dense RBF KCI", "kci_rbf_delta": "Dense RBF × equality KCI",
        "ffci_tetrad": "FFCI", "mrcit_author": "MRCIT", "mixcit_analytic": "MixCIT analytic reference",
    },
    "Moments, neighbors, CRT": {
        "gfcm_author": "GFCM", "cmiknn_mixed": "CMIknnMixed", "crt_oracle": "Oracle CRT",
    },
}
CASE_LABELS = {
    "typed-gaussian": "Continuous Gaussian",
    "typed-discrete": "Binary data",
    "typed-cont-nominal": "Continuous–nominal",
    "typed-cont-nominal-rare": "Rare categories in Z",
    "typed-nominal-nominal": "Nominal pair",
    "typed-cont-ordinal": "Continuous–ordinal",
    "typed-sawtooth": "Sawtooth",
}
OVERVIEW_CASES = ("typed-gaussian", "typed-discrete", "typed-cont-nominal", "typed-sawtooth")


def plot(output, *, overview=False):
    manifest = (ROOT / "suites" / "typed-mixed-accuracy.json").read_bytes()
    suite = json.loads(manifest)
    labels = {method: label for group in METHOD_GROUPS.values() for method, label in group.items()}
    if suite["methods"] and set(suite["methods"]) != labels.keys():
        raise ValueError("Update plot labels for the manifest's method configurations")
    suite["methods"] = list(labels)
    index = _verified_metrics(
        suite, hashlib.sha256(manifest).hexdigest(), ROOT / "results" / "typed-mixed",
        "accuracy-verification.json",
    )
    if overview:
        suite["cases"] = [case for case in suite["cases"] if case["id"] in OVERVIEW_CASES]

    def case_id(case):
        return case["id"]

    size_norm = TwoSlopeNorm(vmin=0, vcenter=0.05, vmax=0.20)
    panels = (
        ("Nom.", _matrix(suite, index, "nominal", case_label=case_id), size_norm, "RdBu_r"),
        ("Cal.", _matrix(suite, index, "matched", case_label=case_id), size_norm, "RdBu_r"),
        ("Power", _matrix(suite, index, "matched", power=True, case_label=case_id), Normalize(0, 1), "viridis"),
    )
    figure = plt.figure(figsize=(11.8 if overview else 16, 6.8), facecolor="white")
    cells = figure.add_gridspec(
        1, len(suite["cases"]), left=.245 if overview else .185, right=.985, bottom=.163, top=.745, wspace=.14,
    )
    boundaries = []
    for methods in list(METHOD_GROUPS.values())[:-1]:
        boundaries.append((boundaries[-1] if boundaries else 0) + len(methods))

    images = {}
    for column, case in enumerate(suite["cases"]):
        case_axes = cells[0, column].subgridspec(1, 3, wspace=.04).subplots()
        for offset, (axis, (caption, matrix, norm, cmap)) in enumerate(zip(case_axes, panels, strict=True)):
            values, annotations, _ = matrix
            shown = {(row, 0): annotations.get((row, column), "–") for row in range(len(labels))}
            methods = list(labels.values()) if column == offset == 0 else None
            images[caption] = _panel(axis, (values[:, column:column+1], shown, None), norm, cmap, [caption], methods)
            for row in boundaries:
                axis.axhline(row-.5, color="white", lw=2)
        middle = case_axes[1].get_position()
        figure.text(
            (middle.x0 + middle.x1) / 2, .81,
            f"{CASE_LABELS[case['id']]}\n$n$ = {case['n']:,}",
            ha="center", va="bottom", fontsize=9.5, weight="semibold", color="#15222c",
        )

    for image, left, ticks, extend in (
        (images["Nom."], .27, [0, .05, .10, .20], "max"),
        (images["Power"], .64, [0, .25, .50, .75, 1], "neither"),
    ):
        bar = figure.colorbar(
            image, cax=figure.add_axes((left, .108, .29, .018)), orientation="horizontal",
            format=PercentFormatter(1), ticks=ticks, extend=extend,
        )
        bar.outline.set_visible(False)

    figure.text(.021, .966, "Type I error and power on typed data", fontsize=19, weight="bold", va="top", color="#15222c")
    figure.text(
        .021, .899,
        "Nom.  Type I error at nominal 5%     Cal.  Type I error after calibration     Power  After calibration",
        fontsize=9.2, color="#314652",
    )
    figure.text(
        .021, .042,
        "–  Not scheduled     NA  No estimate     *  Incomplete calls     Oracle CRT  Uses the true conditional law",
        fontsize=8.8, color="#314652",
    )
    figure.savefig(output, dpi=155)
    plt.close(figure)


if __name__ == "__main__":
    directory = ROOT / "docs" / "figures"
    plot(directory / "typed-mixed.png")
    plot(directory / "typed-overview.png", overview=True)
