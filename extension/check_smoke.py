"""Reject an extension smoke shard if any actual method call failed."""

import csv
from pathlib import Path
import sys


if __name__ == "__main__":
    path = Path(sys.argv[1])
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    failures = [row for row in rows if row["status"] != "ok"]
    if not rows or failures:
        for row in failures:
            print(row["method"], row["status"], row["detail"], file=sys.stderr)
        raise SystemExit(f"{len(failures)} failed calls out of {len(rows)}")
    print(f"Verified {len(rows)} calls in {path.name}")
