#!/usr/bin/env bash
# Reproduce the marginal baselines, training searches and weighted GCM.
set -euo pipefail
umask 077
if (( $# < 2 || $# > 3 )); then
    echo 'Usage: bash extension/replay-baselines.sh PYTHON NEW_OUTPUT [ARCHIVE_DIRECTORY]' >&2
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
    for file in v2.9.0/frequency-v2.9.0.tar.gz v2.13.0/shared-parent-v2.13.0.tar.gz \
            v2.14.0/gp-parent-v2.14.0.tar.gz v2.17.0/direct-parent-v2.17.0.tar.gz \
            v2.17.0/monotone-graph-v2.17.0.tar.gz v2.18.0/pilot-search-v2.18.0.tar.gz \
            v2.18.0/weighted-parent-v2.18.0.tar.gz; do
        curl --fail --location --retry 3 "$url/$file" -o "$archives/${file##*/}"
    done
fi
(
    root=$PWD
    cd -- "$archives"
    sha256sum -c "$root/results/frequency/pilot/SHA256SUMS"
)
"${run[@]}" extension.hsic_baseline "$archives/frequency-v2.9.0.tar.gz" \
    "$out/baseline" --verify-dir results/frequency/baseline
"${run[@]}" extension.monotone_screen "$archives/monotone-graph-v2.17.0.tar.gz" \
    "$out/screen" --verify-dir results/frequency/monotone/screen
"${run[@]}" extension.weighted_parent_summary "$archives/weighted-parent-v2.18.0.tar.gz" \
    "$out/weighted" "$archives" --verify-dir results/shared-parent/weighted
"${run[@]}" extension.pilot_summary "$archives/pilot-search-v2.18.0.tar.gz" \
    "$out/pilot" --verify-dir results/frequency/pilot
echo 'Verified 7 archives and 17 CSV and JSON files.'
