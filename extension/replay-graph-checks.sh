#!/usr/bin/env bash
# Compare the wider HSIC grid, RCoT with larger samples and KCI on new graphs.
set -euo pipefail
umask 077
if (( $# < 2 || $# > 3 )); then
    echo 'Usage: bash extension/replay-graph-checks.sh PYTHON NEW_OUTPUT [ARCHIVE_DIRECTORY]' >&2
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
    for file in v2.9.0/frequency-v2.9.0.tar.gz v2.11.0/size-graph-v2.11.0.tar.gz \
            v2.19.0/large-rcot-v2.19.0.tar.gz v2.19.0/width-prediction-v2.19.0.tar.gz; do
        curl --fail --location --retry 3 "$url/$file" -o "$archives/${file##*/}"
    done
fi
(
    root=$PWD
    cd -- "$archives"
    sha256sum -c "$root/results/frequency/width-prediction/SHA256SUMS"
)
"${run[@]}" extension.hsic_lower "$archives/frequency-v2.9.0.tar.gz" \
    "$out/lower" --verify-dir results/frequency/baseline/lower
"${run[@]}" extension.large_rcot_summary "$archives/large-rcot-v2.19.0.tar.gz" \
    "$out/large-rcot" --reference "$archives/size-graph-v2.11.0.tar.gz" \
    --verify-dir results/frequency/large-rcot
"${run[@]}" extension.width_prediction_summary "$archives/width-prediction-v2.19.0.tar.gz" \
    "$out/width-prediction" --verify-dir results/frequency/width-prediction
"${run[@]}" extension.width_screen "$archives/width-prediction-v2.19.0.tar.gz" \
    "$out/transfer" --verify-dir results/frequency/width-prediction/transfer
echo 'Verified the wider HSIC comparison, larger RCoT searches and KCI prediction.'
