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
    "typed-gaussian": "Gaussian\n",
    "typed-discrete": "Binary\n",
    "typed-cont-nominal": "Cont. to\nnominal",
    "typed-cont-nominal-rare": "Rare Z\n",
    "typed-nominal-nominal": "Nominal\npair",
    "typed-cont-ordinal": "Cont. to\nordinal",
    "typed-sawtooth": "Sawtooth\n",
}


def plot(output):
    manifest = (ROOT / "suites" / "typed-mixed-accuracy.json").read_bytes()
    suite = json.loads(manifest)
    groups = [list(group) for group in METHOD_GROUPS.values()]
    labels = {method: label for group in METHOD_GROUPS.values() for method, label in group.items()}
    if suite["methods"] and set(suite["methods"]) != labels.keys():
        raise ValueError("Update plot labels for the manifest's method configurations")
    suite["methods"] = list(labels)
    index = _verified_metrics(
        suite, hashlib.sha256(manifest).hexdigest(), ROOT / "results" / "typed-mixed",
        "accuracy-verification.json",
    )

    def label(case):
        return CASE_LABELS[case["id"]] + f"\nn={case['n']}"

    nominal = _matrix(suite, index, "nominal", case_label=label)
    attained = _matrix(suite, index, "matched", case_label=label)
    power = _matrix(suite, index, "matched", power=True, case_label=label)

    figure = plt.figure(figsize=(16, 7.2), facecolor="white")
    axes = figure.add_gridspec(1, 3, left=0.215, right=0.985, bottom=0.192, top=0.755, wspace=0.055).subplots()
    size_norm = TwoSlopeNorm(vmin=0, vcenter=0.05, vmax=0.20)
    xticks = [label(case) for case in suite["cases"]]
    size_image = _panel(axes[0], nominal, size_norm, "RdBu_r", xticks, list(labels.values()))
    _panel(axes[1], attained, size_norm, "RdBu_r", xticks)
    power_image = _panel(axes[2], power, Normalize(0, 1), "viridis", xticks)

    for axis, title in zip(axes, ("Nominal Type I error", "Attained Type I error", "Calibrated power"), strict=True):
        figure.text(axis.get_position().x0, 0.882, title, fontsize=13, weight="bold", color="#15222c")
        for label_text, column in (("Continuous", 0), ("Discrete", 1), ("Mixed", 4)):
            axis.text(column, 1.17, label_text, transform=axis.get_xaxis_transform(), ha="center",
                      fontsize=6.6, weight="semibold", color="#314652")
        for boundary in (0.5, 1.5):
            axis.axvline(boundary, color="white", lw=2.5)
        start = 0
        for group in groups[:-1]:
            start += len(group)
            axis.axhline(start-0.5, color="white", lw=2.5)

    start = 0
    for group, methods in METHOD_GROUPS.items():
        figure_y = 0.755 - (start + len(methods) / 2) * (0.755 - 0.192) / len(labels)
        figure.text(0.012, figure_y, group, va="center", fontsize=9.2, weight="semibold", color="#314652")
        start += len(methods)

    for image, left, right, ticks, extend in (
        (size_image, axes[0].get_position().x0, axes[1].get_position().x1, [0, .05, .10, .20], "max"),
        (power_image, axes[2].get_position().x0, axes[2].get_position().x1, [0, .25, .50, .75, 1], "neither"),
    ):
        colorbar = figure.colorbar(image, cax=figure.add_axes((left, .123, right-left, .017)), orientation="horizontal",
                                  format=PercentFormatter(1), ticks=ticks, extend=extend)
        colorbar.outline.set_visible(False)

    figure.text(0.012, .965, "Conditional independence tests across data types", fontsize=21, weight="bold", va="top", color="#15222c")
    figure.text(.012, .073, "Target α = 5%. Compare power with the attained Type I error estimated on a separate null sample.", fontsize=9, color="#314652")
    figure.text(.012, .047, "Blank = unscheduled. NA = unavailable. * = incomplete calls. Oracle CRT uses the true conditional law of X.", fontsize=9, color="#314652")
    figure.text(.012, .021, "Sawtooth adapts MixCIT’s published mechanism. The remaining populations are benchmark designs.", fontsize=9, color="#314652")
    figure.savefig(output, dpi=155)
    plt.close(figure)


if __name__ == "__main__":
    plot(ROOT / "docs" / "figures" / "typed-mixed.png")
