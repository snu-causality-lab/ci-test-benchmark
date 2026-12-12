"""Check dataset digest coverage and reuse in the frozen accuracy suites.

The supplied manifest defines the schedule. The check uses the dataset digests
recorded in the raw call files.
"""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path


SPLITS = ("reference", "null", "alternative")
REQUIRED_COLUMNS = {
    "case",
    "split",
    "alternative",
    "strength",
    "replicate",
    "method",
    "data_sha256",
}
SHA256 = re.compile(r"[0-9a-f]{64}")


def schedule(suite, shard_count):
    """Expand the frozen manifests, where each listed method applies to its case."""
    replicates = suite["replicates"]
    if replicates.keys() != set(SPLITS) or any(
        type(count) is not int or count <= 0 for count in replicates.values()
    ):
        raise ValueError("Invalid suite replicate counts")
    case_shards = {}
    remaining = {}
    for index, case in enumerate(suite["cases"]):
        name = case["id"]
        methods = case.get("methods", suite["methods"])
        if name in case_shards or not methods or len(set(methods)) != len(methods):
            raise ValueError(f"Invalid case declarations for {name!r}")
        case_shards[name] = index % shard_count
        variants = [("reference", "null", 0.0), ("null", "null", 0.0)]
        variants.extend(
            ("alternative", alt, strength) for alt, strength in case["alternatives"]
        )
        if len(variants) < 3 or len(set(variants)) != len(variants):
            raise ValueError(f"Invalid variants for {name!r}")
        for split, alternative, strength in variants:
            for replicate in range(replicates[split]):
                remaining[name, split, alternative, strength, replicate] = set(methods)
    return case_shards, remaining


def verify(suite_path, raw_dir):
    suite_bytes = suite_path.read_bytes()
    suite_sha = hashlib.sha256(suite_bytes).hexdigest()
    suite = json.loads(suite_bytes)
    raw_files = {path.stem: path for path in raw_dir.glob("part-*.csv")}
    sidecars = {path.stem: path for path in raw_dir.glob("part-*.json")}
    if not raw_files or raw_files.keys() != sidecars.keys():
        raise ValueError("Expected matching raw CSVs and shard sidecars")

    shard_count = len(raw_files)
    expected_stems = [f"part-{index:03d}" for index in range(shard_count)]
    if shard_count > len(suite["cases"]) or raw_files.keys() != set(expected_stems):
        raise ValueError("Unexpected raw shard filenames or count")
    case_shards, remaining = schedule(suite, shard_count)

    dataset_digests = {}
    digest_keys = {}
    raw_rows = 0
    shards = []
    for index, stem in enumerate(expected_stems):
        sidecar_bytes = sidecars[stem].read_bytes()
        metadata = json.loads(sidecar_bytes)
        if (
            metadata["suite_sha256"] != suite_sha
            or type(metadata["shard_index"]) is not int
            or metadata["shard_index"] != index
            or type(metadata["shard_count"]) is not int
            or metadata["shard_count"] != shard_count
        ):
            raise ValueError(f"Unexpected suite or shard metadata for {stem}")

        raw_path = raw_files[stem]
        raw_bytes = raw_path.read_bytes()
        with io.TextIOWrapper(
            io.BytesIO(raw_bytes), encoding="utf-8", newline=""
        ) as stream:
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames or []
            if len(set(fields)) != len(fields) or not REQUIRED_COLUMNS <= set(fields):
                raise ValueError(f"Missing or repeated raw columns in {raw_path.name}")
            for row in reader:
                location = f"{raw_path.name} line {reader.line_num}"
                if None in row or None in row.values():
                    raise ValueError(f"Malformed raw row in {location}")
                case, split = row["case"], row["split"]
                if case_shards.get(case) != index:
                    raise ValueError(f"Unexpected case {case!r} in {location}")
                key = (
                    case,
                    split,
                    row["alternative"],
                    float(row["strength"]),
                    int(row["replicate"]),
                )
                method, digest = row["method"], row["data_sha256"]
                if key not in remaining or method not in remaining[key]:
                    raise ValueError(
                        f"Unexpected or repeated call {(*key, method)!r} in {location}"
                    )
                remaining[key].remove(method)
                if not SHA256.fullmatch(digest):
                    raise ValueError(f"Invalid dataset SHA-256 in {location}")
                if dataset_digests.setdefault(key, digest) != digest:
                    raise ValueError(
                        f"Dataset digest differs across methods for {key!r}"
                    )
                first_key = digest_keys.setdefault(digest, key)
                if first_key != key:
                    raise ValueError(
                        f"Dataset digest reused for {first_key!r} and {key!r}"
                    )
                raw_rows += 1
        shards.append(
            {
                "index": index,
                "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
                "sidecar_sha256": hashlib.sha256(sidecar_bytes).hexdigest(),
            }
        )

    for key, absent in remaining.items():
        if absent:
            raise ValueError(f"Missing calls for {key!r}: {sorted(absent)!r}")

    counts = Counter((case, split) for case, split, *_ in dataset_digests)
    return {
        "suite_sha256": suite_sha,
        "datasets_verified": len(dataset_digests),
        "raw_rows_verified": raw_rows,
        "datasets_by_case_and_split": {
            case: {split: counts[case, split] for split in SPLITS}
            for case in case_shards
        },
        "raw_shards": shards,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path, help="frozen JSON suite manifest")
    parser.add_argument(
        "raw", type=Path, help="directory with all raw CSVs and sidecars"
    )
    parser.add_argument("output", type=Path, help="new path for the verification JSON")
    args = parser.parse_args()
    result = verify(args.suite, args.raw)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
