#!/usr/bin/env bash
# Reproduce the configuration, network and orientation comparisons.
set -euo pipefail
umask 077
if (( $# < 2 || $# > 3 )); then
    echo 'Usage: bash extension/replay-settings.sh PYTHON NEW_OUTPUT [ARCHIVE_DIRECTORY]' >&2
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
            v2.12.0/balanced-graph-v2.12.0.tar.gz v2.13.0/cv-graph-v2.13.0.tar.gz \
            v2.15.0/graph-settings-v2.15.0.tar.gz v2.15.0/network-adjustment-v2.15.0.csv.gz; do
        curl --fail --location --retry 3 "$url/$file" -o "$archives/${file##*/}"
    done
fi
(
    root=$PWD
    cd -- "$archives"
    sha256sum -c "$root/results/frequency/settings/SHA256SUMS"
)
"${run[@]}" extension.resolved_orientation "$archives" "$out/resolved" \
    --verify-dir results/frequency/orientation/resolved
"${run[@]}" extension.network_adjustment --replay "$archives/network-adjustment-v2.15.0.csv.gz" \
    "$out/adjustment" --verify-dir results/networks/adjustment
"${run[@]}" extension.graph_settings_summary "$archives/graph-settings-v2.15.0.tar.gz" \
    "$out/settings" "$archives" --verify-dir results/frequency/settings
echo 'Verified six archives and 16 CSV and JSON files.'
