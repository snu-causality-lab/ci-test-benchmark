import csv
import json

import pytest

from extension.verify_runtime import RESOURCE_FIELDS, THREAD_SETTINGS, verify


def _write_rows(path, fields, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def cost_tables(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    sidecar = raw / "part-000.json"
    sidecar.write_text(json.dumps({
        "host": "node",
        "platform": "Linux",
        "cpu_affinity": [9],
        "threads": dict.fromkeys(THREAD_SETTINGS, "1"),
        "execution_mode": "cold_worker",
    }))
    key = {"case": "case", "split": "null", "alternative": "null", "strength": 0.0}
    sample = dict(key, method="test", status="ok", **dict.fromkeys(RESOURCE_FIELDS, 2.0))
    failed = dict(key, method="test", status="timeout")
    reference = dict(sample, split="reference")
    _write_rows(raw / "part-000.csv", sample, [sample, failed, reference])
    metrics = tmp_path / "metrics.csv"
    summary = dict(
        key, method="test", calibration="nominal", alpha=.05, attempted=2,
        completed=1, execution_mode="cold_worker",
        **{f"{quantile}_{field}": 2.0 for field in RESOURCE_FIELDS for quantile in ("p50", "p95")},
    )
    return raw, metrics, summary


@pytest.mark.parametrize("problem", ["missing", "duplicate", "attempted", "warm"])
def test_cold_resource_verification_rejects_incomplete_or_mismatched_tables(cost_tables, problem):
    raw, metrics, summary = cost_tables
    rows = [summary]
    if problem == "missing":
        rows.clear()
    elif problem == "duplicate":
        rows.append(summary)
    elif problem == "attempted":
        summary["attempted"] = 1
    else:
        sidecar = raw / "part-000.json"
        sidecar.write_text(sidecar.read_text().replace("cold_worker", "reusable_worker"))
    _write_rows(metrics, summary, rows)
    with pytest.raises(ValueError):
        verify(raw, metrics)


def test_cold_resource_verification_checks_nominal_rows_and_skips_reference(cost_tables):
    raw, metrics, summary = cost_tables
    _write_rows(metrics, summary, [summary, dict(summary, calibration="matched")])
    assert verify(raw, metrics)["resource_quantiles_verified"] == 8
