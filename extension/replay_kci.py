"""Replay the KCI dimension study and its fresh replication from the published archive."""

import argparse
import csv
from hashlib import file_digest
import json
from pathlib import Path
import tarfile

from extension import check_kci_dimension, check_kci_tables, kci_dimension_summary
from extension import kci_replication_summary, plot_kci_dimension
from extension.challenge import check
from extension.kci_dimension import ROOT, digest


EXPECTED = ROOT / "results/kci-dimension"
PIN = "9978d16bd97c7448980ba3e52715fcd5fe7c9c8acf8f895c66f9f6b6004ecf2f"


def verify_replication(directory, table):
    """Recount decisions using CSV rows alone, independently of the generator and aggregation."""
    counts = {}
    for shard in sorted(directory.glob("*.csv")):
        with shard.open() as f:
            for row in csv.DictReader(f):
                key = row["case"], row["method"], row["split"]
                v = counts.setdefault(key, [0, 0, 0])
                v[0] += 1
                if row["status"] == "ok":
                    v[1] += 1
                    v[2] += float(row["p"]) <= .05
    with table.open() as f:
        for row in csv.DictReader(f):
            key = row["case"], row["method"], row["split"]
            expected = [int(row[k]) for k in ("scheduled", "completed", "rejections")]
            check(counts.pop(key) == expected, "inconsistent replication counts")
    check(not counts, "incomplete replication table")


def replay(archive, work, v2):
    with archive.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == PIN, "unexpected trial archive")
    work.mkdir(exist_ok=False, parents=True)
    raw = work / "raw"
    with tarfile.open(archive) as data:
        data.extractall(raw, filter="data")
    main, extra = work / "screen", work / "fresh"
    grid, gp, replication = raw / "grid", raw / "gp", raw / "replication"
    kci_dimension_summary.summarize(grid, gp, main)
    plot_kci_dimension.render(main / "rates.csv", main)
    kci_replication_summary.summarize(replication, grid, extra)
    verify_replication(replication, extra / "replication.csv")
    for path in (*main.iterdir(), *extra.iterdir()):
        check(digest(path) == digest(EXPECTED / path.name), f"changed file: {path.name}")
    counts = check_kci_tables.verify(grid, gp, main)
    check(counts == json.loads((EXPECTED / "counts.json").read_bytes()), "changed grid counts")
    report = check_kci_dimension.verify(grid, work / "independent.json", v2)
    recorded = json.loads((EXPECTED / "independent.json").read_bytes())
    if v2 is not None:
        check(report["baseline"]["draws"] == recorded["baseline"]["draws"], "missing baseline checks")
    # The numerical check enforces its own tolerances across BLAS implementations.
    for mode, fields in report["checks"].items():
        check(fields["draws"] == recorded["checks"][mode]["draws"], "missing numerical checks")
    for key in ("manifest_sha256", "raw_ordered_sha256", "cases", "splits", "rep"):
        check(report[key] == recorded[key], f"unexpected probe inputs: {key}")
    print("Reproduced KCI tables, receipts and figures. Compared to original v2 baseline:", v2 is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--v2", type=Path, help="unpacked v2.0.0 challenge-raw directory")
    args = parser.parse_args()
    replay(args.archive, args.work, args.v2)
