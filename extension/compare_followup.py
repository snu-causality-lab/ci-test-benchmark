"""Check a regenerated study against the stored results, allowing new resource measurements."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path


RESULTS = Path(__file__).resolve().parents[1]/"results"
STUDIES = {
    "repeat": RESULTS/"shared-parent/repeat",
    "rare": RESULTS/"rare-categories",
    "training": RESULTS/"frequency/large-rcot/selected",
    "tail": RESULTS/"frequency/large-rcot/tail",
}
MEASUREMENTS = {"cpu_s", "wall_s", "rss_mib", "median_cpu_s", "median_wall_s",
                "total_cpu_s", "total_wall_s", "max_worker_mib", "max_peak_mib"}


def read(path):
    record = json.loads((path/"summary.json").read_bytes())
    tables = record.pop("tables")
    archive = "training_sha256" if "training_sha256" in record else "archive_sha256"
    key = record.pop(archive)
    if len(key) != 64 or any(c not in "0123456789abcdef" for c in key):
        raise ValueError("missing archive fingerprint")
    if not tables or set(tables) != {p.name for p in path.glob("*.csv")}:
        raise ValueError("incomplete table list")
    for name, value in tables.items():
        if sha256((path/name).read_bytes()).hexdigest() != value:
            raise ValueError(f"stale table fingerprint for {name}")
    return record, sorted(tables)


def compare(expected, actual):
    if expected.resolve() == actual.resolve():
        raise ValueError("supply a separate regeneration directory")
    receipt, names = read(expected)
    if read(actual) != (receipt, names):
        raise ValueError("different study inputs, analysis or summary")
    total = 0
    for name in names:
        with (expected/name).open(newline="") as a, (actual/name).open(newline="") as b:
            first, second = csv.reader(a), csv.reader(b)
            fields = next(first)
            if fields != next(second) or len(set(fields)) != len(fields):
                raise ValueError(f"different header in {name}")
            for i, (x, y) in enumerate(zip(first, second, strict=True), 2):
                for key, left, right in zip(fields, x, y, strict=True):
                    if key not in MEASUREMENTS and left != right:
                        raise ValueError(f"different {key} in {name} row {i}")
                total += 1
    return len(names), total


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", choices=STUDIES)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    tables, rows = compare(STUDIES[args.study], args.output)
    print(f"Matched {tables} tables and {rows} rows excluding resource measurements.")
