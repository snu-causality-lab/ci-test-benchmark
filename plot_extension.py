"""Draw the README overview from verified extension and categorical replay tables."""

import argparse
import hashlib
import json
from pathlib import Path

from plot_holdout import METHOD_LABELS as HOLDOUT_METHOD_LABELS
from plot_holdout import _matrix, _metric_index

import matplotlib as mpl
from matplotlib import pyplot as plt
from matplotlib.colors import Normalize, TwoSlopeNorm
from matplotlib.ticker import PercentFormatter
import numpy as np


ROOT = Path(__file__).resolve().parent
CASE_LABELS = {
    "extension-copula": "Copula",
    "extension-tails": "Tail",
    "extension-mixed": "Mixed",
    "extension-discrete-dense": "Dense",
    "extension-discrete-sparse": "Sparse",
}
ALTERNATIVE_LABELS = {
    "directional": "Directional",
    "sign_switch": "Sign flip",
    "tail_agreement": "Agree",
    "tail_switch": "Switch",
    "graded": "Graded",
    "symmetric": "Symmetric",
    "correlation": "Corr.",
}
METHOD_LABELS = {
    **HOLDOUT_METHOD_LABELS,
    "blitz_author": "BLITZ",
    "fastkci_author": "FastKCI",
    "ciml_author": "CIml",
    "cdcsis_author": "Distance covariance",
    "cg_lrt_micd": "Gaussian LRT (micd)",
    "wuci_author": "wUCI",
    "g2_stratified_asymptotic": "G² asymptotic",
    "g2_stratified_perm": "G² permutation",
}


def _verified_metrics(suite, suite_digest, folder, receipt_name, selected_shards=None):
    metrics = folder / "accuracy" / "metrics.csv"
    receipt = json.loads((folder / receipt_name).read_text())
    if (
        receipt["suite_sha256"] != suite_digest
        or receipt["summary_sha256"]["metrics.csv"]
        != hashlib.sha256(metrics.read_bytes()).hexdigest()
        or receipt["selected_shards"] != selected_shards
    ):
        raise ValueError(f"Verification does not match the expected suite or table: {metrics}")

    cases = suite["cases"]
    selected = cases if selected_shards is None else [cases[i] for i in selected_shards]
    replicates = suite["replicates"]
    base_calls = replicates["reference"] + replicates["null"]
    expected_calls = {
        case["id"]: len(case["methods"]) * (
            base_calls + len(case["alternatives"]) * replicates["alternative"]
        )
        for case in selected
    }
    statuses = receipt["statuses_by_case"]
    if {c: sum(counts.values()) for c, counts in statuses.items()} != expected_calls:
        raise ValueError(f"Unexpected case or call coverage: {metrics}")

    expected = {
        (case["id"], method, "nominal", alt, strength): (
            "null" if alt == "null" else "alternative"
        )
        for case in selected
        for method in case["methods"]
        for alt, strength in [("null", 0.0), *case["alternatives"]]
    }
    index = _metric_index(metrics)
    if not expected.keys() <= index.keys():
        raise ValueError(f"Missing nominal estimates: {metrics}")
    for key, split in list(expected.items()):
        if int(index[key]["reference_completed"]) == replicates["reference"]:
            case, method, _, alt, strength = key
            expected[case, method, "matched", alt, strength] = split
    if index.keys() != expected.keys() or any(
        row["split"] != expected[key] for key, row in index.items()
    ):
        raise ValueError(f"Unexpected method, alternative, or calibration coverage: {metrics}")
    return index


def _case_label(case):
    return f"{CASE_LABELS[case['id']]}\n{case['n']}, {case['dz']}"


def _panel(axis, matrix, norm, colors, labels, method_labels=None):
    values, annotations, _ = matrix
    cmap = mpl.colormaps[colors].with_extremes(bad="#e7ebee")
    image = axis.imshow(values, cmap=cmap, norm=norm, aspect="auto")
    for (i, j), label in annotations.items():
        rgb = image.cmap(image.norm(values[i, j]))[:3]
        linear = [v / 12.92 if v < 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        luminance = sum(v * weight for v, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
        axis.text(
            j, i, label, ha="center", va="center", fontsize=9,
            color="white" if luminance <= 0.179 else "#000000",
        )
    n_rows, n_columns = values.shape
    axis.set_xticks(range(n_columns), labels, fontsize=8.4, linespacing=1.18)
    axis.set_yticks(
        range(n_rows),
        method_labels if method_labels is not None else [""] * n_rows,
        fontsize=9.8,
    )
    axis.xaxis.tick_top()
    axis.tick_params(which="both", length=0, pad=5, labelcolor="#15222c")
    axis.set_xticks(np.arange(n_columns + 1) - 0.5, minor=True)
    axis.set_yticks(np.arange(n_rows + 1) - 0.5, minor=True)
    axis.grid(which="minor", color="#ffffff", linewidth=0.64)
    for spine in axis.spines.values():
        spine.set_visible(False)
    return image


def plot(output):
    manifest = (ROOT / "suites" / "extension-frozen.json").read_bytes()
    suite = json.loads(manifest)
    cases = suite["cases"]
    suite_digest = hashlib.sha256(manifest).hexdigest()
    categorical = [i for i, case in enumerate(cases) if case["family"] == "categorical"]
    original = _verified_metrics(
        suite, suite_digest, ROOT / "results" / "extension-accuracy", "verification.json"
    )
    corrected = _verified_metrics(
        suite, suite_digest, ROOT / "results" / "extension-categorical",
        "categorical-intervals.json", categorical,
    )
    corrected_cases = {cases[i]["id"] for i in categorical}
    index = {key: value for key, value in original.items() if key[0] not in corrected_cases}
    index.update(corrected)

    nominal = _matrix(suite, index, "nominal", case_label=_case_label)
    attained = _matrix(suite, index, "matched", case_label=_case_label)
    power = _matrix(suite, index, "matched", power=True, case_label=_case_label)

    fig = plt.figure(figsize=(12.4, 7.5), facecolor="white")
    grid = fig.add_gridspec(
        1, 3, left=0.145, right=0.99, bottom=0.175, top=0.802, wspace=0.055,
        width_ratios=(4.3, 4.3, 9.4),
    )
    axes = grid.subplots()
    size_norm = TwoSlopeNorm(vmin=0, vcenter=0.05, vmax=0.20)
    labels = [METHOD_LABELS[method] for method in suite["methods"]]
    size_image = _panel(axes[0], nominal, size_norm, "RdBu_r", nominal[2], labels)
    _panel(axes[1], attained, size_norm, "RdBu_r", attained[2])

    power_labels = [
        f"{ALTERNATIVE_LABELS[alt]}\n{strength:.2f}"
        for case in cases for alt, strength in case["alternatives"]
    ]
    power_image = _panel(axes[2], power, Normalize(0, 1), "viridis", power_labels)
    column = 0
    for case in cases:
        count = len(case["alternatives"])
        axes[2].text(
            column + (count - 1) / 2, 1.084, CASE_LABELS[case["id"]],
            transform=axes[2].get_xaxis_transform(), ha="center",
            fontsize=9, weight="semibold", color="#15222c",
        )
        if column:
            axes[2].axvline(column - 0.5, color="#ffffff", linewidth=2)
        column += count

    fig.text(
        0.018, 0.974, "Type I error and power of conditional independence tests",
        fontsize=20, weight="bold", va="top", color="#15222c",
    )
    fig.text(
        0.018, 0.925, "Extension benchmark  ·  Target α = 5%  ·  Rejection rates in percent",
        fontsize=10.5, va="top", color="#314652",
    )
    for axis, title in zip(
        axes, ("Type I error at nominal 5%", "Type I error after calibration", "Power after calibration")
    ):
        fig.text(
            axis.get_position().x0, 0.881, title,
            fontsize=10.8, weight="semibold", color="#15222c",
        )

    first, second, third = [axis.get_position() for axis in axes]
    for image, x0, x1, ticks, extend in (
        (size_image, first.x0, second.x1, [0, 0.05, 0.10, 0.20], "max"),
        (power_image, third.x0, third.x1, [0, 0.25, 0.50, 0.75, 1], "neither"),
    ):
        bar = fig.colorbar(
            image, cax=fig.add_axes((x0, 0.126, x1 - x0, 0.016)),
            orientation="horizontal", format=PercentFormatter(1, decimals=0),
            ticks=ticks, extend=extend,
        )
        bar.outline.set_visible(False)
        bar.ax.tick_params(length=2, labelsize=9, labelcolor="#15222c")
    fig.text(
        0.018, 0.070,
        "Type I columns show sample size and conditioning dimension. Power columns show alternative strength.",
        fontsize=9, color="#314652",
    )
    fig.text(
        0.018, 0.046,
        "Calibration uses separate simulated null data. Read power alongside the Type I error after calibration.",
        fontsize=9, color="#314652",
    )
    fig.text(
        0.018, 0.022,
        "Blank gray = unscheduled. NA = estimate unavailable. * = incomplete calls. "
        "Dense and sparse categorical cells use the corrected replay.",
        fontsize=9, color="#314652",
    )
    fig.savefig(output, dpi=175)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output", type=Path, nargs="?",
        default=ROOT / "docs" / "figures" / "extension-overview.png",
    )
    plot(parser.parse_args().output)
