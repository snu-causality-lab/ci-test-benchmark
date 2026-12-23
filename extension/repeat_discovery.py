"""Repeat two draws per scenario and method from scratch, independent of the trace replay."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from extension.check_discovery import require
from extension.discovery import schedule, source_id, trial


def selections():
    return [(i, case, n, method) for i, (case, n, method, start) in enumerate(schedule())
            if n == 250 and start == 0]


def scientific_record(row):
    return {k: v for k, v in row.items() if k not in ("wall_s", "cpu_s", "peak_mib")}


def repeat(directory, index):
    i, case, n, method = selections()[index]
    lines = (directory / f"{i:04d}.jsonl").read_bytes().splitlines()
    require(json.loads(lines[0])["source"] == source_id(), "source mismatch")
    checksum, calls = sha256(), 0
    for rep in (0, 1):
        # Run the method before reading the reference answers.
        new = scientific_record(trial(case, n, method, rep))
        old = scientific_record(json.loads(lines[rep + 1]))
        payload = json.dumps(new, sort_keys=True, allow_nan=False).encode()
        require(json.loads(payload) == old, f"repeat mismatch for {case['id']} {method} {rep}")
        checksum.update(payload)
        calls += len(new["answers"])
    return dict(case=case["id"], n=n, method=method, datasets=2, calls=calls, sha256=checksum.hexdigest())


def collect(directory, target):
    expected, checksum = selections(), sha256()
    require(len(list(directory.glob("*.json"))) == len(expected), "incomplete repeats")
    count = 0
    for index, (_, case, n, method) in enumerate(expected):
        row = json.loads((directory / f"{index:02d}.json").read_bytes())
        require((row["case"], row["n"], row["method"], row["datasets"]) ==
                (case["id"], n, method, 2), "wrong repeat block")
        count += row["calls"]
        checksum.update(bytes.fromhex(row["sha256"]))
    result = dict(n=250, replicates=[0, 1], method_scenario_pairs=len(expected),
                  repeated_searches=2 * len(expected), unique_answers=count,
                  ordered_scientific_digests_sha256=checksum.hexdigest())
    with target.open("x") as out:
        print(json.dumps(result, indent=2), file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("index", type=int, choices=range(len(selections())), nargs="?")
    args = parser.parse_args()
    if args.index is None:
        collect(args.directory, args.output)
        raise SystemExit
    result = repeat(args.directory, args.index)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / f"{args.index:02d}.json").open("x") as out:
        print(json.dumps(result), file=out)
