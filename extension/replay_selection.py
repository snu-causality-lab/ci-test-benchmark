"""Replay the v2.5.0 comparisons using the published trials and the v2.2.0 controls."""

import argparse
from hashlib import file_digest
from pathlib import Path
import subprocess
import sys

from extension.replay_kci_controls import EXPECTED, unpack
from extension.summarize_networks import require


RESULTS = EXPECTED.parent
ASSETS = {"binary-sign-v2.5.0.csv.gz", "kci-screen-v2.5.0.tar.gz", "network-scores-v2.5.0.csv.gz"}


def verify_inputs(folder, receipt):
    seen = set()
    for line in receipt.read_text().splitlines():
        checksum, name = line.split()
        require(name in ASSETS and name not in seen, "unexpected or duplicate trial archive")
        with (folder / name).open("rb") as stream:
            require(file_digest(stream, "sha256").hexdigest() == checksum, f"wrong archive {name}")
        seen.add(name)
    require(seen == ASSETS, "incomplete trial archive list")


def compare(expected, actual):
    names = {p.name for p in expected.iterdir() if p.suffix in {".json", ".csv"}}
    outputs = {p.name for p in actual.iterdir() if p.suffix in {".json", ".csv"}}
    require(names and names == outputs, f"unexpected table list for {actual.name}")
    for name in sorted(names):
        require((expected / name).read_bytes() == (actual / name).read_bytes(),
                f"mismatch {actual.name}/{name}")
    return len(names)


def replay(folder, controls, work):
    verify_inputs(folder, RESULTS / "kci-screen/SHA256SUMS")
    work.mkdir(parents=True, exist_ok=False)
    unpack(controls, (EXPECTED / "SHA256SUMS").read_text().split()[0], work / "original")
    count = 0
    for study, module, arguments in (
        ("binary-sign", "binary_sign_summary", [folder / "binary-sign-v2.5.0.csv.gz"]),
        ("kci-screen", "kci_screen_summary", [folder / "kci-screen-v2.5.0.tar.gz", work / "original/controls"]),
        ("networks/local", "network_local", ["--replay", folder / "network-scores-v2.5.0.csv.gz"]),
    ):
        destination = work / Path(study).name
        subprocess.run([sys.executable, "-m", "extension." + module, *arguments, destination], check=True)
        count += compare(RESULTS / study, destination)
    print(f"Reproduced {count} tables and run records from the four archives.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "controls", "work"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    replay(args.folder.resolve(), args.controls.resolve(), args.work)
