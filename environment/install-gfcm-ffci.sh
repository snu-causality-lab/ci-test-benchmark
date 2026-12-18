#!/usr/bin/env bash
set -euo pipefail
umask 077

python=${1:?Pass the benchmark Python executable}
destination=${2:?Pass a new directory for the GFCM and FFCI runtime}
mkdir -- "$destination"
cd -- "$destination"

gfcm=87ef91def09b683b52ab04ddf505f2b407f41e53
tetrad=acd876e87223452709516bc9037a04087e92244b
jre=OpenJDK21U-jre_x64_linux_hotspot_21.0.9_10.tar.gz
curl --fail --silent --show-error --location --retry 2 \
    "https://codeload.github.com/averinpa/gfcm/tar.gz/$gfcm" -o gfcm.tar.gz
curl --fail --silent --show-error --location --retry 2 \
    "https://raw.githubusercontent.com/cmu-phil/py-tetrad/$tetrad/pytetrad/resources/tetrad-current.jar" \
    -o tetrad.jar
curl --fail --silent --show-error --location --retry 2 \
    "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.9%2B10/$jre" \
    -o "$jre"

sha256sum --check <<'EOF'
115d972b415ea06e550941f237364ebaed8aaca4032279cdf6ee80ec24112d7a  gfcm.tar.gz
e2073ae80f6bb2fe33e531153575427e3570f2695dd71cbe558d4c086d8adc9e  tetrad.jar
aeab55d064a1a27a3744b0880b9b414077b4ed2b1790817eea3df60aec946431  OpenJDK21U-jre_x64_linux_hotspot_21.0.9_10.tar.gz
EOF

mkdir java python
tar -xzf "$jre" --strip-components=1 -C java
tar -xzf gfcm.tar.gz --strip-components=1 -C python "gfcm-$gfcm/gfcm"
"$python" -m pip install --no-deps --target python JPype1==1.6.0
java/bin/java -version
