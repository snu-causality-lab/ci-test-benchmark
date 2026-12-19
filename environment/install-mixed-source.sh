#!/usr/bin/env bash
set -euo pipefail
umask 077

destination=${1:?Pass a new directory for the pinned mixed test sources}
mkdir -- "$destination"
cd -- "$destination"

revision=0cc3a72af3db5a5280fc7ca60bea97acd338c387
cran=https://cran.r-project.org/src/contrib/Archive/MXM/MXM_1.5.5.tar.gz
for name in RCIT.py utils.py; do
    curl --fail --silent --show-error --location --retry 2 \
        "https://raw.githubusercontent.com/DAMO-DI-ML/AAAI2022-HCM/$revision/$name" -o "$name"
done
curl --fail --silent --show-error --location --retry 2 "$cran" -o MXM_1.5.5.tar.gz

sha256sum --check <<'EOF'
3222d155918daad285a01032c91e45d50dd1ad91971a0b7a0066c18bf7a164d7  RCIT.py
4b32fb9e453b3d33c837c7b1fc586a0a411518dc62d2003162fa9173e860604e  utils.py
943d7d3ff8496bad43329614922795b0777fa0787fdfd98f71d90a1a9c952497  MXM_1.5.5.tar.gz
EOF
