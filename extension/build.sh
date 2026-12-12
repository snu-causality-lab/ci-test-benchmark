#!/usr/bin/env bash
set -euo pipefail
umask 077

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
runtime="$root/extension/runtime.sh"
mkdir -p "$root/vendor" "$root/r-library" "$root/r-micd"
cd "$root/vendor"

fetch() {
    local name=$1 url=$2 expected=$3 archived_url=${4:-}
    if [[ ! -f "$name" ]]; then
        if ! curl --fail --location --retry 2 --silent --show-error "$url" -o "$name.download"; then
            [[ -n "$archived_url" ]] || return 1
            curl --fail --location --retry 2 --silent --show-error "$archived_url" -o "$name.download"
        fi
        mv -- "$name.download" "$name"
    fi
    printf '%s  %s\n' "$expected" "$name" | sha256sum -c -
}

fetch_cran() {
    local name=$1 release=$2 checksum=$3 archive
    archive="${name}_${release}.tar.gz"
    fetch "$archive" "$cran/$archive" "$checksum" "$cran/Archive/$name/$archive"
}

install_r() {
    local target=$1 archive=$2
    bash "$runtime" R CMD INSTALL --no-multiarch -l "$target" "$archive"
}

unpack_conda() {
    local file=$1 target=$2 archive
    archive=$(unzip -Z1 "$file" | awk '/^pkg-.*\.tar\.zst$/ {print}')
    mkdir -p "$target"
    unzip -p "$file" "$archive" | bash "$runtime" zstd -d | tar -xf - -C "$target"
}

case "${1:?Pass python or r}" in
python)
    mkdir -p ciml
    cd ciml
    revision=ba122c170cad21b097e1f8695dc4231beea04cc7
    source_url="https://raw.githubusercontent.com/mensxmachina/CIml/$revision"
    fetch CIml.py "$source_url/CIml.py" 36feaa230f0d31a39859e7e4348a645c5c1e03b0ae3d9d9904cb37773666dd1e
    fetch utils_variables.py "$source_url/utils_variables.py" 0e2a49a470c941f9e61e21084204eb5e5c079c7ebf6cd787fa4e58cd49370d46
    fetch LICENSE "$source_url/LICENSE" 77ac49f4e2b2731b4af514148bb64d50c650ce6619092a2affd11e1178eb394b
    printf '%s\n' 'xgboost-cpu==3.1.3 --hash=sha256:a7079aeca33e27b8b6d9967f84201b33942ed565178eda8db83ad0b59f17c033' \
        > "$root/vendor/python-requirements.txt"
    bash "$runtime" python -m pip install --only-binary=:all: --require-hashes --no-deps \
        --target "$root/python" -r "$root/vendor/python-requirements.txt"
    ;;
r)
    mkdir -p r
    cd r
    cran=https://cran.r-project.org/src/contrib
    gmp=gmp-6.3.0-hfd2156b_3.conda
    fetch "$gmp" "https://conda.anaconda.org/conda-forge/linux-64/$gmp" f36c336efc874f346a53a9011f67e997f9faac505562cc18c13b6d399cfe61c7
    if [[ ! -f "$root/vendor/native-gmp/include/gmp.h" ]]; then
        unpack_conda "$gmp" "$root/vendor/native-gmp"
    fi
    r_gmp=r-gmp-0.7_5.1-r45h3697838_0.conda
    fetch "$r_gmp" "https://conda.anaconda.org/conda-forge/linux-64/$r_gmp" 15ff1d732bba3568b26110fa1f3f359238d33c593070e8892f8576fa6c049757
    if [[ ! -s "$root/r-library/gmp/Meta/package.rds" ]]; then
        unpack_conda "$r_gmp" "$root/vendor/r-gmp"
        cp -a "$root/vendor/r-gmp/lib/R/library/gmp" "$root/r-library/"
    fi
    while read -r pkg release sha; do
        fetch_cran "$pkg" "$release" "$sha"
        install_r "$root/r-library" "${pkg}_${release}.tar.gz"
    done < "$root/environment/r-extension-archives.txt"
    fetch UCI.tar.gz https://codeload.github.com/Ilmunk/UCI/tar.gz/8a2d43faa36628fa93c2d31119735b41a1a13780 745e39d2fd459e40a7d9a1038a5ac6493da4e05574a7ef7da13cda572146f440
    blitz=cc72285b1cc8d5581ae9e5faacf8cbcf1edc626c
    fetch BLITZ.tar.gz "https://codeload.github.com/ericstrobl/BLITZ/tar.gz/$blitz" b9f73568f6c1f25fe596688009e91f1739ca2e7475f397c464b2c6709e75550f
    tar -xzf UCI.tar.gz
    awk -v sha=8a2d43faa36628fa93c2d31119735b41a1a13780 'NF {print} END {print "RemoteSha: " sha}' "UCI-8a2d43faa36628fa93c2d31119735b41a1a13780/DESCRIPTION" > UCI-description
    mv UCI-description "UCI-8a2d43faa36628fa93c2d31119735b41a1a13780/DESCRIPTION"
    install_r "$root/r-library" "UCI-8a2d43faa36628fa93c2d31119735b41a1a13780"
    tar -xzf BLITZ.tar.gz
    awk -v sha="$blitz" 'NF {print} END {print "RemoteSha: " sha}' "BLITZ-$blitz/DESCRIPTION" > BLITZ-description
    mv BLITZ-description "BLITZ-$blitz/DESCRIPTION"
    install_r "$root/r-library" "BLITZ-$blitz"
    ;;
*)
    printf 'Unknown setup stage %s\n' "$1" >&2
    exit 2
    ;;
esac
