"""Plot the nominal size, attained size and matched power of a frozen suite."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np


METHOD_LABELS = {
    "fisher_z": "Fisher-Z",
    "kci_causal_learn": "KCI empirical",
    "kci_causal_learn_median": "KCI median",
    "rcit_causal_learn": "RCIT",
    "rcot_causal_learn": "RCoT",
    "rcot_causal_learn_rff25": "RCoT, 25 Z features",
    "splitkci_fixed": "SplitKCI",
    "gcm_krr": "GCM-KRR",
    "gcm_krr_low_ridge": "GCM-KRR, lower ridge",
    "wgcm_gam_author": "WGCM-GAM",
    "cmiknn_tigramite": "CMIknn",
    "sdcit_author": "SDCIT",
    "crt_gaussian": "Gaussian CRT",
    "crt_local_kde": "Local-density CRT",
    "crt_oracle": "Oracle CRT",
    "cmiknn_mixed": "CMIknnMixed",
}
FAMILY_LABELS = {
    "gaussian_copula": "Copula",
    "tail_coupling": "Tail",
    "continuous_binary": "Mixed",
}
ALTERNATIVE_LABELS = {
    "directional": "Directional",
    "sign_switch": "Sign switch",
    "tail_agreement": "Tail agreement",
    "tail_switch": "Tail switch",
    "graded": "Graded",
    "symmetric": "Symmetric",
}


def _case_label(case):
    return f"{FAMILY_LABELS[case['family']]}\n{case['n']}, {case['dz']}"


def _metric_index(path):
    index = {}
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if float(row["alpha"]) != 0.05:
                continue
            key = (
                row["case"],
                row["method"],
                row["calibration"],
                row["alternative"],
                float(row["strength"]),
            )
            if key in index:
                raise ValueError(f"duplicate metric {key}")
            index[key] = row
    return index


def _matrix(suite, index, calibration, *, power=False, case_label=_case_label):
    columns = [
        (case, alternative, strength)
        for case in suite["cases"]
        for alternative, strength in (
            case["alternatives"] if power else [("null", 0.0)]
        )
    ]
    values = np.full((len(suite["methods"]), len(columns)), np.nan)
    labels = {}
    for i, method in enumerate(suite["methods"]):
        for j, (case, alt, strength) in enumerate(columns):
            if method not in case.get("methods", suite["methods"]):
                continue
            row = index.get((case["id"], method, calibration, alt, strength))
            if row is None and calibration == "nominal":
                raise ValueError(f"missing nominal results for {case['id']}, {method}")
            if row is None or not row["rejection_rate"]:
                labels[i, j] = "NA"
                continue
            rate = float(row["rejection_rate"])
            values[i, j] = rate
            partial = row["completed"] != row["attempted"]
            labels[i, j] = f"{100 * rate:.1f}" + ("*" if partial else "")
    case_labels = [
        f"{case_label(case)}\n{ALTERNATIVE_LABELS.get(alt, alt)}"
        if power
        else case_label(case)
        for case, alt, _ in columns
    ]
    return values, labels, case_labels


def _draw_panel(figure, axis, data, title, colors, limit, *, methods=None):
    values, labels, xlabels = data
    cmap = matplotlib.colormaps[colors].copy()
    cmap.set_bad("#efefef")
    image = axis.imshow(values, cmap=cmap, vmin=0, vmax=limit, aspect="auto")
    for (i, j), label in labels.items():
        rgba = image.cmap(image.norm(values[i, j]))
        luminance = 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]
        axis.text(
            j,
            i,
            label,
            ha="center",
            va="center",
            fontsize=7.5,
            color="white" if luminance < 0.35 else "#132127",
        )
    axis.set_xticks(range(len(xlabels)), xlabels, fontsize=7.5)
    axis.xaxis.tick_top()
    axis.tick_params(length=0, pad=6)
    axis.set_yticks(
        range(values.shape[0]), methods or [""] * values.shape[0], fontsize=9
    )
    axis.set_title(title, fontsize=13, loc="left", pad=20)
    for spine in axis.spines.values():
        spine.set_visible(False)
    figure.colorbar(
        image,
        ax=axis,
        orientation="horizontal",
        fraction=0.05,
        pad=0.07,
        extend="max" if np.any(values > limit) else "neither",
        format=PercentFormatter(1, decimals=0),
    )


def _platform_note(suite, manifest_bytes, metrics, verification):
    if verification is None:
        return ""
    verified = json.loads(verification.read_text())
    if (
        verified["suite_sha256"] != hashlib.sha256(manifest_bytes).hexdigest()
        or verified["summary_sha256"]["metrics.csv"]
        != hashlib.sha256(metrics.read_bytes()).hexdigest()
    ):
        raise ValueError("verification refers to a different suite or metrics CSV")
    by_host = {}
    for case in suite["cases"]:
        host = verified["platforms_by_case"][case["id"]]["host"]
        by_host.setdefault(host, []).append(_case_label(case).replace("\n", " "))
    assignments = [f"{host} ({' / '.join(cases)})" for host, cases in by_host.items()]
    return "\nExecution hosts are " + " · ".join(assignments) + "."


def plot(manifest, metrics, output, verification=None):
    manifest_bytes = manifest.read_bytes()
    suite = json.loads(manifest_bytes)
    provenance = metrics.with_name("provenance.json")
    if provenance.exists():
        digest = hashlib.sha256(manifest_bytes).hexdigest()
        if json.loads(provenance.read_text())["suite_sha256"] != digest:
            raise ValueError("metrics provenance refers to a different manifest")
    index = _metric_index(metrics)
    for case in suite["cases"]:
        for method in case.get("methods", suite["methods"]):
            for alt, strength in case["alternatives"]:
                if (case["id"], method, "nominal", alt, strength) not in index:
                    raise ValueError(
                        f"missing nominal power for {case['id']}, {method}, {alt}"
                    )
    case_count = len(suite["cases"])
    alternative_count = sum(len(case["alternatives"]) for case in suite["cases"])
    figure, axes = plt.subplots(
        1,
        3,
        figsize=(max(11.5, 3.8 + 0.65 * (2 * case_count + alternative_count)), 8),
        width_ratios=(case_count, case_count, alternative_count),
        layout="constrained",
    )
    figure.suptitle("Conditional independence in the frozen evaluation", fontsize=18)
    figure.supxlabel(
        "Column headings show population, sample size and conditioning dimension. "
        "Percentages are point estimates at target α = .05.\n"
        "Blank gray cells were unscheduled. NA marks an unavailable estimate "
        "and * marks some failed attempts."
        + _platform_note(suite, manifest_bytes, metrics, verification),
        fontsize=8,
    )
    _draw_panel(
        figure,
        axes[0],
        _matrix(suite, index, "nominal"),
        "Nominal type I error",
        "YlOrRd",
        0.20,
        methods=[METHOD_LABELS.get(m, m) for m in suite["methods"]],
    )
    _draw_panel(
        figure,
        axes[1],
        _matrix(suite, index, "matched"),
        "Attained type I error",
        "YlOrRd",
        0.20,
    )
    _draw_panel(
        figure,
        axes[2],
        _matrix(suite, index, "matched", power=True),
        "Size-matched power",
        "viridis",
        1.0,
    )
    figure.savefig(output, bbox_inches="tight")
    plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("metrics", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verification", type=Path)
    args = parser.parse_args()
    plot(args.manifest, args.metrics, args.output, args.verification)
