#!/bin/bash
# Fetch only the pinned fitted networks and the source tarball.
set -euo pipefail
umask 077
mkdir raw
while IFS=, read -r id source panel nodes arcs parents reference object; do
  if [ "$id" = id ]; then continue; fi
  curl -fsSL --retry 2 --max-time 60 "https://www.bnlearn.com/bnrepository/$object" -o "raw/${object##*/}"
done < networks.csv
curl -fsSL --retry 2 --max-time 60 https://cran.r-project.org/src/contrib/bnlearn_5.3.tar.gz -o raw/bnlearn_5.3.tar.gz ||
  curl -fsSL --retry 2 --max-time 60 https://cran.r-project.org/src/contrib/Archive/bnlearn/bnlearn_5.3.tar.gz -o raw/bnlearn_5.3.tar.gz
sha256sum -c sources.sha256
