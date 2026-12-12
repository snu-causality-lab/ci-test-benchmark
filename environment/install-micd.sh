#!/usr/bin/env bash
set -euo pipefail
umask 077

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
runtime=${CI_BENCHMARK_RUNTIME:?Set CI_BENCHMARK_RUNTIME to the base runtime directory}
runtime=$(cd -- "$runtime" && pwd -P)
micromamba="$runtime/bin/micromamba"
prefix="$runtime/micd-dependencies"
overlay="$project/r-micd"
lock="$project/environment/micd-linux-64.lock"
if [[ ! -d "$project/r-library/cdcsis" || ! -f "$lock" || -e "$prefix" ]]; then
    printf 'Install the common R overlay first and use a fresh micd dependency prefix. The recorded micd lock is required.\n' >&2
    exit 2
fi
if [[ -L "$overlay" ]] || [[ -d "$overlay" && -n "$(find "$overlay" -mindepth 1 -print -quit)" ]]; then
    printf 'The checkout already has a micd overlay. Reuse its runtime or use a fresh checkout for a new installation.\n' >&2
    exit 2
fi
export MAMBA_ROOT_PREFIX="$runtime/mamba" TMPDIR="$runtime/tmp"
"$micromamba" create --yes --prefix "$prefix" --file "$lock"

archive="$runtime/micd_1.1.2.tar.gz"
cran=https://cran.r-project.org/src/contrib
curl --fail --location --retry 2 "$cran/micd_1.1.2.tar.gz" -o "$archive" ||
    curl --fail --location --retry 2 "$cran/Archive/micd/micd_1.1.2.tar.gz" -o "$archive"
printf '%s  %s\n' 6412e286d8b259b6949e97868d49bd348cf99dffc0441675a0675ec7f7efd467 "$archive" |
    sha256sum -c -
"$micromamba" run --prefix "$prefix" R CMD INSTALL "$archive"

base_library="$runtime/env/author-env/lib/R/library"
mkdir -p -- "$overlay"
for source in "$prefix/lib/R/library/"*; do
    name=${source##*/}
    if [[ -f "$source/DESCRIPTION" && ! -e "$base_library/$name" &&
          ! -e "$project/r-library/$name" && ! -e "$overlay/$name" ]]; then
        ln -s -- "$source" "$overlay/$name"
    fi
done
bash "$project/extension/runtime.sh" Rscript --vanilla -e \
    'stopifnot(as.character(packageVersion("micd")) == "1.1.2"); loadNamespace("micd")'
