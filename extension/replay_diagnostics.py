"""Replay the v2.6.0 sensitivity analyses from the six named release assets."""

import argparse
from hashlib import file_digest
from pathlib import Path
import subprocess
import sys

from extension import direction_pairs, healthcare_subsets, kci_conservative_summary, robustness_archive
from extension.replay_kci_controls import unpack
from extension.replay_selection import compare, RESULTS
from extension.summarize_networks import require


CONTROLS = "kci-controls-v2.2.0.tar.gz"
DIRECTION = "ci-robustness-v2.4.0.tar.gz"
SCORES = "network-scores-v2.5.0.csv.gz"
SCREEN = "kci-screen-v2.5.0.tar.gz"
EXTENDED = "kci-conservative-v2.6.0.tar.gz"
ANSWERS = "healthcare-answers-v2.6.0.csv.gz"


def pins(folder, receipts):
    expected = {CONTROLS, DIRECTION, SCORES, SCREEN, EXTENDED, ANSWERS}
    found = {}
    for receipt in receipts:
        for line in receipt.read_text().splitlines():
            checksum, name = line.split()
            if name not in expected:
                continue
            require(name not in found, "duplicate archive receipt")
            with (folder / name).open("rb") as stream:
                require(file_digest(stream, "sha256").hexdigest() == checksum, f"wrong archive for {name}")
            found[name] = checksum
    require(found.keys() == expected, "missing archive receipts")
    return found


def run(folder, work):
    studies = ("kci-controls", "direction", "kci-screen", "kci-conservative")
    checksums = pins(folder, [RESULTS / study / "SHA256SUMS" for study in studies])
    work.mkdir(parents=True, exist_ok=False)
    unpack(folder / CONTROLS, checksums[CONTROLS], work / "original")
    robustness_archive.verify(folder / DIRECTION, work / "previous", results=RESULTS)
    direction_pairs.run(work / "previous/directions", work / "pairs")
    count = compare(RESULTS / "direction/pairs", work / "pairs")
    kci_conservative_summary.summarize(folder / EXTENDED, work / "original/controls",
                                       work / "settings", screen=folder / SCREEN)
    count += compare(RESULTS / "kci-conservative", work / "settings")
    subprocess.run([sys.executable, "-m", "extension.healthcare_summary", "--replay",
                    folder / ANSWERS, folder / SCORES, work / "healthcare"], check=True)
    count += compare(RESULTS / "networks/healthcare-bank", work / "healthcare")
    healthcare_subsets.run(folder / ANSWERS, folder / SCORES, work / "subsets")
    count += compare(RESULTS / "networks/healthcare-bank/subsets", work / "subsets")
    print(f"Verified six archives and reproduced {count} tables and run records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    run(args.folder, args.work)
