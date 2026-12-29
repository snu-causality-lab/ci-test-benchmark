#!/usr/bin/env bash
# Verify archived calls, the paired null screen and the three figures.
set -euo pipefail
umask 077

if (( $# < 2 || $# > 3 )); then
    echo 'Usage: bash extension/replay-paired.sh PYTHON NEW_OUTPUT [ARCHIVE_DIRECTORY]' >&2
    exit 2
fi
python=$1
out=$2
archives=${3:-"$out/archives"}
prior=sign-dimensions-v2.7.0.tar.gz
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
cpu=$("$python" - <<'PY'
import json, os, platform
from importlib.metadata import version
from pathlib import Path

plan = json.loads(Path("suites/sign-dimensions.json").read_bytes())
if platform.python_version() != plan["python"] or any(version(k) != v for k, v in plan["packages"].items()):
    raise SystemExit("Use the Python and package versions in suites/sign-dimensions.json")
print(min(os.sched_getaffinity(0)))
PY
)
run=(taskset --cpu-list "$cpu" "$python" -m)
mkdir -- "$out"
if (( $# == 2 )); then
    mkdir -- "$archives"
    url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
    for file in "v2.7.0/$prior" v2.9.0/{sign-defaults,gp-sign,frequency}-v2.9.0.tar.gz v2.10.0/{fisher,paired-grid}-v2.10.0.tar.gz \
            v2.11.0/{ffci-permute,gcm-cv,size-sign,size-graph}-v2.11.0.tar.gz \
            v2.12.0/{balanced-graph,gcm-model,graph-queries}-v2.12.0.tar.gz \
            v2.13.0/{cv-graph,graph-nulls,shared-parent}-v2.13.0.tar.gz \
            v2.14.0/gp-parent-v2.14.0.tar.gz; do
        curl --fail --location --retry 3 "$url/$file" -o "$archives/${file##*/}"
    done
fi
(
    root=$PWD
    cd -- "$archives"
    awk -v file="$prior" '$2 == file' "$root/results/sign-dimensions/SHA256SUMS" | sha256sum -c -
    sha256sum -c "$root/results/paired-screen/SHA256SUMS"
    sha256sum -c "$root/results/paired-grid/SHA256SUMS"
    sha256sum -c "$root/results/paired-grid/cv/SHA256SUMS"
    sha256sum -c "$root/results/frequency/balanced/SHA256SUMS"
    sha256sum -c "$root/results/frequency/nulls/SHA256SUMS"
    sha256sum -c "$root/results/shared-parent/gp/SHA256SUMS"
)

"${run[@]}" extension.sign_dimensions_summary "$archives/$prior" "$out/sign-dimensions" --verify
"${run[@]}" extension.sign_defaults_summary "$archives/sign-defaults-v2.9.0.tar.gz" \
    "$out/sign-defaults" --prior "$archives/$prior" --verify
"${run[@]}" extension.gp_sign_summary "$archives/gp-sign-v2.9.0.tar.gz" "$archives/$prior" \
    "$out/gp-sign" --verify-dir results/gp-sign
"${run[@]}" extension.frequency_summary "$archives/frequency-v2.9.0.tar.gz" \
    "$out/frequency" --verify-dir results/frequency

# The screen and heat map read the tracked rates, checked byte for byte above.
"${run[@]}" extension.paired_screen "$out/paired-screen"
for file in pairs.csv thresholds.csv; do
    cmp "$out/paired-screen/$file" "results/paired-screen/$file"
done
"${run[@]}" extension.plot_sign_dimensions "$out/sign-defaults/rates.svg" --defaults
"${run[@]}" extension.plot_frequency "$out/frequency/contrasts.csv" "$out/frequency/adjacency.svg"
cmp "$out/sign-defaults/rates.svg" results/sign-defaults/rates.svg
cmp "$out/frequency/adjacency.svg" results/frequency/adjacency.svg
"${run[@]}" extension.fixed_alpha > "$out/fixed.csv"
cmp "$out/fixed.csv" results/frequency/shared-alpha/contrasts.csv
"${run[@]}" extension.paired_grid_summary "$archives/paired-grid-v2.10.0.tar.gz" "$out/paired-grid" --verify
"${run[@]}" extension.high_dimensional "$out/bounds.csv"
cmp "$out/bounds.csv" results/high-dimensional/bounds.csv
"${run[@]}" extension.frequency_fisher_summary "$archives/fisher-v2.10.0.tar.gz" "$out/fisher" \
    --reference "$archives/frequency-v2.9.0.tar.gz" --verify-dir results/frequency/fisher
"${run[@]}" extension.ffci_permute_summary "$archives/ffci-permute-v2.11.0.tar.gz" \
    "$archives/sign-defaults-v2.9.0.tar.gz" "$out/ffci-permute" --verify-dir results/sign-defaults/permutation
"${run[@]}" extension.gcm_cv_summary "$archives/gcm-cv-v2.11.0.tar.gz" \
    "$archives/paired-grid-v2.10.0.tar.gz" "$out/gcm-cv" --verify-dir results/paired-grid/cv
"${run[@]}" extension.size_sign_summary "$archives/size-sign-v2.11.0.tar.gz" \
    "$archives/paired-grid-v2.10.0.tar.gz" "$out/size-sign" --verify-dir results/paired-grid/size
"${run[@]}" extension.plot_sign_transfer "$out/transfer.svg"
cmp "$out/transfer.svg" results/paired-grid/cv/transfer.svg
"${run[@]}" extension.size_graph_summary "$archives/size-graph-v2.11.0.tar.gz" \
    "$out/size-graph" --reference "$archives/frequency-v2.9.0.tar.gz" --verify-dir results/frequency/size
"${run[@]}" extension.gcm_model_summary "$archives/gcm-model-v2.12.0.tar.gz" \
    "$archives/gcm-cv-v2.11.0.tar.gz" "$out/gcm-model" --verify-dir results/paired-grid/model
"${run[@]}" extension.graph_queries_summary "$archives/graph-queries-v2.12.0.tar.gz" "$out/graph-queries" \
    --frequency "$archives/frequency-v2.9.0.tar.gz" --fisher "$archives/fisher-v2.10.0.tar.gz" \
    --verify-dir results/frequency/queries
"${run[@]}" extension.balanced_graph_summary "$archives/balanced-graph-v2.12.0.tar.gz" "$out/balanced-graph" \
    --reference "$archives/frequency-v2.9.0.tar.gz" --size-archive "$archives/size-graph-v2.11.0.tar.gz" \
    --verify-dir results/frequency/balanced
"${run[@]}" extension.cv_graph_summary "$archives/cv-graph-v2.13.0.tar.gz" "$out/cv-graph" \
    --reference "$archives/frequency-v2.9.0.tar.gz" --balanced-archive "$archives/balanced-graph-v2.12.0.tar.gz" \
    --verify-dir results/frequency/cv
"${run[@]}" extension.graph_nulls_summary "$archives/graph-nulls-v2.13.0.tar.gz" "$out/graph-nulls" \
    --queries "$archives/graph-queries-v2.12.0.tar.gz" --balanced "$archives/balanced-graph-v2.12.0.tar.gz" \
    --verify-dir results/frequency/nulls
"${run[@]}" extension.shared_parent_summary "$archives/shared-parent-v2.13.0.tar.gz" "$out/shared-parent" \
    --verify-dir results/shared-parent
"${run[@]}" extension.frequency_orientation "$archives" "$out/orientation" \
    --verify-dir results/frequency/orientation
"${run[@]}" extension.orientation_conflicts "$archives" "$out/conflicts" \
    --verify-dir results/frequency/orientation/conflicts
"${run[@]}" extension.gp_parent_summary "$archives/gp-parent-v2.14.0.tar.gz" \
    "$archives/shared-parent-v2.13.0.tar.gz" "$out/gp-parent" --verify-dir results/shared-parent/gp
echo 'Verified seventeen archives, 88 CSV and JSON files, and three SVG figures.'
