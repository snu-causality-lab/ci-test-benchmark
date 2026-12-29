"""Replay v2.4.0 and the OLS diagnostic from the two pinned trial archives.

The published analysis uses the archived p-values and timings. All generated tables
and receipts must match byte for byte, including source and helper hashes. Use the
release checkout and recorded environment. The optional v2.0/v2.1 raw comparisons
in direction_summary are outside this two-archive replay.
"""

import argparse
from hashlib import file_digest
import json
from pathlib import Path

from extension import collider_checks, collider_summary, direction_check, direction_summary
from extension import ols_sensitivity, paired_archive, robustness_archive
from extension.summarize_networks import require


ROOT = Path(__file__).resolve().parents[1] / "results"
OUTPUTS = {
    "direction": ("rates.csv", "contrasts.csv", "resources.csv", "summary.json", "independent.json"),
    "collider-rules": ("scores.csv", "trials.csv", "summary.json"),
    "collider-rules/checks": ("by-graph.csv", "decomposition.csv", "summary.json"),
    "sign-extension": ("ols.csv",),
}


def check_archive(path, suite, filename):
    fields = (ROOT / suite / "SHA256SUMS").read_text().split()
    require(len(fields) == 2 and fields[1] == filename, f"unexpected archive receipt for {suite}")
    with path.open("rb") as stream:
        require(file_digest(stream, "sha256").hexdigest() == fields[0], f"wrong archive for {suite}")


def compare(work):
    for folder, names in OUTPUTS.items():
        for name in names:
            path = Path(folder) / name
            require((work / path).read_bytes() == (ROOT / path).read_bytes(), f"mismatch {path}")


def replay(robustness, paired, work):
    require(not work.exists() and not work.is_symlink(), "choose a fresh work directory")
    check_archive(robustness, "direction", "ci-robustness-v2.4.0.tar.gz")
    check_archive(paired, "nonlinear-graphs", "ci-paired-v2.3.0.tar.gz")
    work.mkdir(parents=True)
    raw, prior = work / "raw", work / "paired"
    robustness_archive.verify(robustness, raw, results=ROOT)
    paired_archive.verify(paired, prior, results=ROOT)

    direction, collider = work / "direction", work / "collider-rules"
    direction_summary.summarize(raw / "directions", direction)
    independent = direction_check.verify(raw / "directions", direction)
    with (direction / "independent.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(independent, indent=2, sort_keys=True, allow_nan=False) + "\n")
    graphs, majority = prior / "graph-raw", raw / "majority"
    collider_summary.run(graphs, majority, collider)
    collider_checks.verify(graphs, majority, collider / "checks", scores=collider)
    ols_sensitivity.run(prior / "sign-raw", work / "sign-extension")
    compare(work)
    print("Verified both archives and reproduced all direction, collider and OLS tables and receipts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("robustness", "paired", "work"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    replay(args.robustness, args.paired, args.work)
