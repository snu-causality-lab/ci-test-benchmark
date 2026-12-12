#!/usr/bin/env bash
set -euo pipefail
umask 077

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
previous=${CI_BENCHMARK_RUNTIME:?Set CI_BENCHMARK_RUNTIME to the pinned release environment directory}
export MAMBA_ROOT_PREFIX="$root/cache/mamba"
export XDG_CACHE_HOME="$root/cache" TMPDIR="$root/tmp" PIP_CACHE_DIR="$root/cache/pip"
export R_LIBS_USER="$root/r-library:$root/r-micd" RPY2_CFFI_MODE=ABI
export LD_LIBRARY_PATH="$root/vendor/native-gmp/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$root/python:$root/vendor/ciml:$previous/env/sdcit-overlay:$previous/env/sdcit-source"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 NUMBA_NUM_THREADS=1 BLIS_NUM_THREADS=1
mkdir -p -- "$XDG_CACHE_HOME" "$TMPDIR"

exec "$previous/bin/micromamba" run --prefix "$previous/env/author-env" "$@"
