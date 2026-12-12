#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# -lt 1 || $# -gt 2 || (${2:-} != "" && $2 != "--with-sdcit") ]]; then
    printf 'Usage: bash environment/install-release.sh NEW_RUNTIME_DIRECTORY [--with-sdcit]\n' >&2
    exit 2
fi
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 ]]; then
    printf 'The recorded environment lock is for Linux x86-64.\n' >&2
    exit 2
fi

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
micromamba=$(realpath -- "$(command -v micromamba)")
mkdir -p -- "$(dirname -- "$1")"
mkdir -- "$1"
runtime=$(cd -- "$1" && pwd -P)
prefix="$runtime/env/author-env"
export MAMBA_ROOT_PREFIX="$runtime/mamba" PIP_CACHE_DIR="$runtime/pip-cache" TMPDIR="$runtime/tmp"
export RPY2_CFFI_MODE=ABI PYTHONNOUSERSITE=1
mkdir -p -- "$runtime/bin" "$runtime/env" "$TMPDIR"
ln -s -- "$micromamba" "$runtime/bin/micromamba"

"$micromamba" create --yes --prefix "$prefix" --file "$project/environment/conda-linux-64.lock"
run=("$micromamba" run --prefix "$prefix")
"${run[@]}" python -m pip install --no-deps -r "$project/environment/requirements-release.txt"

archive="$runtime/weightedGCM_0.1.2.tar.gz"
cran=https://cran.r-project.org/src/contrib
curl --fail --location --retry 2 "$cran/weightedGCM_0.1.2.tar.gz" -o "$archive" ||
    curl --fail --location --retry 2 "$cran/Archive/weightedGCM/weightedGCM_0.1.2.tar.gz" -o "$archive"
printf '%s  %s\n' f9fdf5d0a9684532c1d7aac0d83ce08c6fafe3bdc14c258c4a1556e8f1581729 "$archive" |
    sha256sum -c -
"${run[@]}" R CMD INSTALL "$archive"

if [[ ${2:-} == --with-sdcit ]]; then
    source="$runtime/env/sdcit-source"
    revision=a4c990d2976653a3815ee6da3e5e2f3c2931ab0c
    git clone https://github.com/sanghack81/SDCIT.git "$source"
    git -C "$source" checkout --detach "$revision"
    archive="$runtime/blossom5-v2.05.src.tar.gz"
    curl --fail --location --retry 2 https://pub.ista.ac.at/~vnk/software/blossom5-v2.05.src.tar.gz -o "$archive"
    printf '%s  %s\n' 6bb2fabaa4a5eb957385c81f2cdad139454afebbdb19d6deea61ced5f7c06489 "$archive" |
        sha256sum -c -
    tar -xzf "$archive" -C "$source"
    mv "$source/blossom5-v2.05.src" "$source/blossom5"
    build="$runtime/sdcit-build"
    "${run[@]}" python -m pip install --no-deps --target "$build" \
        Cython==3.1.4 setuptools==80.9.0 wheel==0.45.1
    "${run[@]}" env PYTHONPATH="$build" CC=gcc CXX=g++ python -m pip install \
        --no-deps --no-build-isolation --editable "$source"
fi
