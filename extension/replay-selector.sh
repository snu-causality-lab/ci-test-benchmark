#!/usr/bin/env bash
# Reproduce the fixed-query selection and marginal HSIC comparisons.
set -euo pipefail
umask 077
if (( $# < 2 || $# > 3 )); then
    echo 'Usage: bash extension/replay-selector.sh PYTHON NEW_OUTPUT [ARCHIVE_DIRECTORY]' >&2
    exit 2
fi
python=$1
out=$2
archives=${3:-"$out/archives"}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONHASHSEED=0
cpu=$("$python" - <<'PY'
import json, os, platform
from importlib.metadata import version
from pathlib import Path
plan = json.loads(Path("suites/sign-dimensions.json").read_bytes())
if platform.python_version() != plan["python"] or any(version(k) != v for k, v in plan["packages"].items()):
    raise SystemExit("Use the environment in suites/sign-dimensions.json")
print(min(os.sched_getaffinity(0)))
PY
)
run=(taskset --cpu-list "$cpu" "$python" -m)
mkdir -- "$out"
if (( $# == 2 )); then
    mkdir -- "$archives"
    url=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
    for file in v2.9.0/frequency-v2.9.0.tar.gz v2.12.0/graph-queries-v2.12.0.tar.gz \
            v2.12.0/balanced-graph-v2.12.0.tar.gz v2.13.0/cv-graph-v2.13.0.tar.gz \
            v2.13.0/graph-nulls-v2.13.0.tar.gz v2.15.0/graph-settings-v2.15.0.tar.gz \
            v2.16.0/graph-selector-v2.16.0.tar.gz; do
        curl --fail --location --retry 3 "$url/$file" -o "$archives/${file##*/}"
    done
fi
(
    root=$PWD
    cd -- "$archives"
    sha256sum -c "$root/results/frequency/selector/SHA256SUMS"
)
"${run[@]}" extension.graph_marginal "$archives" "$out/marginal" \
    --verify-dir results/frequency/settings/marginal
"${run[@]}" extension.graph_selector_summary "$archives/graph-selector-v2.16.0.tar.gz" \
    "$out/selector" "$archives" --verify-dir results/frequency/selector
echo 'Verified seven archives and 11 CSV and JSON files.'
