"""Package or replay paired KCI controls alongside the published grid."""

import argparse
import gzip
from hashlib import file_digest, sha256
import io
import json
from pathlib import Path
import tarfile

from extension import check_kci_controls, check_kci_reselection, kci_controls_summary, kci_reselection
from extension.plot_kci_controls import render
from extension.challenge import check
from extension.kci_dimension import ROOT, digest
from extension.replay_kci import PIN as GRID_PIN

EXPECTED = ROOT / "results/kci-controls"
FILENAME = "kci-controls-v2.2.0.tar.gz"


def assemble(raw, out):
    record = json.loads((EXPECTED / "controls.json").read_bytes())
    out.mkdir(parents=True, exist_ok=False)
    path = out / FILENAME
    temp = path.with_suffix(".partial")
    with temp.open("xb") as f, gzip.GzipFile("", mode="wb", fileobj=f, mtime=0) as stream:
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for suffix, key in (("csv", "ordered_sha256"), ("json", "metadata_sha256")):
                h = sha256()
                for j in range(record["shards"]):
                    name = f"{j:04d}.{suffix}"
                    data = (raw / name).read_bytes()
                    check(not any(s in data for s in (b"@", b"/home/", b"/Users/", b"/shared/", b"/mnt/",
                                                      b"PRIVATE KEY", b"github_pat_", b"ghp_")), "unexpected metadata")
                    h.update(sha256(data).digest())
                    entry = tarfile.TarInfo("controls/" + name)
                    entry.size = len(data)
                    tar.addfile(entry, io.BytesIO(data))
                check(h.hexdigest() == record[key], "different " + suffix + " files")
    temp.rename(path)
    (out / "SHA256SUMS").write_text(f"{digest(path)}  {FILENAME}\n")
    print(digest(path), path.stat().st_size)


def unpack(archive, expected, output):
    with archive.open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == expected, f"unexpected archive {archive.name}")
        f.seek(0)
        with tarfile.open(fileobj=f) as data:
            data.extractall(output, filter="data")


def compare_verification(evidence, previous):
    # The in-memory probe tuple is a JSON array on disk. Compare serialized values.
    def canonical(report):
        record = json.loads(json.dumps(report, allow_nan=False))
        for stats in record["numerical"].values():
            # The numerical checker already enforces the tolerance across BLAS implementations.
            del stats["max_abs_difference"]
        return record

    check(canonical(evidence) == canonical(previous), "different control verification")


def replay(archive, grid_archive, work):
    pin, name = (EXPECTED / "SHA256SUMS").read_text().split()
    check(name == FILENAME, "incorrect controls release")
    work.mkdir(parents=True, exist_ok=False)
    unpack(archive, pin, work / "raw")
    unpack(grid_archive, GRID_PIN, work / "old")
    raw, grid, replication = work / "raw/controls", work / "old/grid", work / "old/replication"
    new, tuning = work / "new", work / "tuning"
    kci_controls_summary.summarize(raw, new)
    (new / "controls.svg").write_text(render(new), encoding="utf-8")
    kci_reselection.run(grid, tuning)
    for path in (*new.iterdir(), *tuning.iterdir()):
        check(digest(path) == digest(EXPECTED / path.name), f"changed table or receipt {path.name}")
    scalar = check_kci_reselection.verify(grid, tuning)
    check(scalar == json.loads((EXPECTED / "scalar.json").read_bytes()), "changed selection verification")
    evidence = check_kci_controls.verify(raw, grid, replication, new)
    previous = json.loads((EXPECTED / "independent.json").read_bytes())
    compare_verification(evidence, previous)
    print("Reproduced all control and reselection tables and checked numerical decisions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pack = commands.add_parser("pack")
    pack.add_argument("raw", type=Path)
    pack.add_argument("output", type=Path)
    verify = commands.add_parser("replay")
    for name in ("archive", "grid_archive", "work"):
        verify.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.command == "pack":
        assemble(args.raw, args.output)
    else:
        replay(args.archive, args.grid_archive, args.work)
