#!/usr/bin/env bash
set -euo pipefail
umask 077

python=${1:?Pass the benchmark Python interpreter}
destination=${2:?Pass a fresh replay environment directory}
mkdir -- "$destination"
cd -- "$destination"
mkdir author python

curl -fsSL --retry 2 \
    https://raw.githubusercontent.com/averinpa/gfcm/87ef91def09b683b52ab04ddf505f2b407f41e53/experiments/dgp.py \
    -o author/gfcm_dgp.py
curl -fsSL --retry 2 \
    https://raw.githubusercontent.com/oanaipopescu/cmiknnmixed/27dea3dfd6686b9e87348aca13d40f6114ba889f/experiments/cit/post_augmented_model.py \
    -o author/popescu_dgp.py
sha256sum --check <<'EOF'
d2b3a25563a1679a8714dbfde3dbecb7c49996493acdb206f9dc0422635d84be  author/gfcm_dgp.py
431c2c2e17a52246ceca83f0bc43e716921599a5b11e37491acf126dee2570da  author/popescu_dgp.py
EOF

cat > requirements.txt <<'EOF'
dagsampler==0.4.0 --hash=sha256:3452de62da004680f65b6347372e2024d0a99faf2e1e726c6ef5bf2224f2c0cd
networkx==3.4.2 --hash=sha256:df5d4365b724cf81b8c6a7312509d0c22386097011ad1abe274afd5e9d3bbc5f
EOF
"$python" -m pip install --no-deps --only-binary=:all: --require-hashes --target python -r requirements.txt
