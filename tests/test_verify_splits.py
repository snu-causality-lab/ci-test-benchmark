import csv
import hashlib
import json

import pytest

from verify_splits import verify


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def write_rows(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def archived_calls(tmp_path):
    suite = tmp_path / "suite.json"
    suite.write_text(
        json.dumps(
            {
                "replicates": {"reference": 1, "null": 1, "alternative": 1},
                "methods": ["first", "second"],
                "cases": [
                    {"id": "one", "alternatives": [["signal", 0.5]]},
                    {
                        "id": "two",
                        "alternatives": [["signal", 0.5]],
                        "methods": ["first"],
                    },
                ],
            }
        )
    )
    raw = tmp_path / "raw"
    raw.mkdir()
    for index, case, methods in (
        (0, "one", ("first", "second")),
        (1, "two", ("first",)),
    ):
        stem = raw / f"part-{index:03d}"
        stem.with_suffix(".json").write_text(
            json.dumps(
                {
                    "suite_sha256": sha(suite.read_bytes()),
                    "shard_index": index,
                    "shard_count": 2,
                }
            )
        )
        rows = []
        for split, alt, strength in (
            ("reference", "null", 0.0),
            ("null", "null", 0.0),
            ("alternative", "signal", 0.5),
        ):
            digest = sha(f"{case}/{split}".encode())
            for method in methods:
                rows.append(
                    dict(
                        case=case,
                        split=split,
                        alternative=alt,
                        strength=strength,
                        replicate=0,
                        method=method,
                        data_sha256=digest,
                    )
                )
        write_rows(stem.with_suffix(".csv"), rows)
    return suite, raw


def test_complete_paired_schedule(archived_calls):
    suite, raw = archived_calls
    report = verify(suite, raw)
    assert report["suite_sha256"] == sha(suite.read_bytes())
    assert report["datasets_verified"] == 6
    assert report["raw_rows_verified"] == 9
    assert report["datasets_by_case_and_split"] == {
        "one": {"reference": 1, "null": 1, "alternative": 1},
        "two": {"reference": 1, "null": 1, "alternative": 1},
    }
    assert report["raw_shards"][0] == {
        "index": 0,
        "raw_sha256": sha((raw / "part-000.csv").read_bytes()),
        "sidecar_sha256": sha((raw / "part-000.json").read_bytes()),
    }


@pytest.mark.parametrize(
    "defect, message",
    [
        ("duplicate_split_digest", "reused.*reference.*null"),
        ("duplicate_case_digest", "reused.*one.*two"),
        ("unpaired_digest", "differs across methods"),
        ("repeated_call", "Unexpected or repeated call"),
        ("missing_dataset", "Missing calls"),
        ("missing_method", "Missing calls"),
        ("invalid_digest", "Invalid dataset SHA-256"),
        ("wrong_case", "Unexpected case"),
        ("wrong_suite", "Unexpected suite or shard metadata"),
        ("wrong_shard", "Unexpected suite or shard metadata"),
        ("missing_sidecar", "Expected matching raw CSVs"),
    ],
)
def test_rejects_invalid_raw_evidence(archived_calls, defect, message):
    suite, raw = archived_calls
    path = raw / "part-000.csv"
    if defect == "duplicate_case_digest":
        path = raw / "part-001.csv"
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    sidecar = path.with_suffix(".json")

    if defect == "duplicate_split_digest":
        rows[2]["data_sha256"] = rows[3]["data_sha256"] = rows[0]["data_sha256"]
    elif defect == "duplicate_case_digest":
        rows[0]["data_sha256"] = sha(b"one/reference")
    elif defect == "unpaired_digest":
        rows[1]["data_sha256"] = sha(b"different input")
    elif defect == "repeated_call":
        rows.insert(1, rows[0].copy())
    elif defect == "missing_dataset":
        del rows[:2]
    elif defect == "missing_method":
        del rows[1]
    elif defect == "invalid_digest":
        rows[0]["data_sha256"] = "not a digest"
    elif defect == "wrong_case":
        rows[0]["case"] = "two"
    elif defect == "wrong_suite":
        suite.write_text(suite.read_text() + "\n")
    elif defect == "wrong_shard":
        metadata = json.loads(sidecar.read_text())
        sidecar.write_text(json.dumps(dict(metadata, shard_index=1)))
    elif defect == "missing_sidecar":
        sidecar.unlink()
    write_rows(path, rows)

    with pytest.raises(ValueError, match=message):
        verify(suite, raw)
