"""Small paired examples for matching the number of tuning settings."""

import csv
import io
import json

import numpy as np
import pytest

from extension import equal_tuning_summary as summary


def inputs():
    methods = ["a", "b", "c"]
    plan = dict(alpha=.05, band=[.025, .075])
    # One rejection in twenty is eligible. The last resample contains
    # two copies of the sole rejection for every setting.
    rows = np.arange(20)
    idx = {s: np.array([rows, rows[::-1], rows // 2]) for s in summary.DEVELOPMENT}
    streams = {(m, s): np.array([.05] * k + [.3] * (20-k))
               for j, m in enumerate(methods) for s in idx for k in [1 if s == "dev_null" else j + 1]}
    return methods, plan, idx, streams


def test_reselect_each_arm_then_fall_back_to_its_default():
    methods, plan, idx, streams = inputs()
    rows, winners = summary.select(plan, 0, methods, streams, idx)
    assert list(winners) == ["c", "c", "a"]
    assert rows[2]["chosen"] and rows[2]["bootstrap_weight"] == .5
    assert not rows[2]["fallback"] and rows[0]["fallback_rate"] == .5
    # An incomplete development stream cannot become eligible just because
    # a bootstrap resample happened to omit the failed draw.
    streams["c", "dev_localized"][-1] = np.nan
    idx["dev_localized"][1] = np.zeros(20, dtype=int)
    rows, winners = summary.select(plan, 0, methods, streams, idx)
    assert not rows[2]["complete"] and not rows[2]["eligible"]
    assert list(winners) == ["b", "b", "a"]


def test_tie_and_no_eligible_candidate():
    methods, plan, idx, streams = inputs()
    streams["a", "dev_local_3"] = streams["c", "dev_local_3"]
    streams["a", "dev_localized"] = streams["c", "dev_localized"]
    rows, _ = summary.select(plan, 0, methods, streams, idx)
    assert rows[0]["chosen"] and not rows[0]["fallback"]
    for m in methods:
        streams[m, "dev_null"][:] = .2
    rows, winners = summary.select(plan, 0, methods, streams, idx)
    assert rows[0]["chosen"] and rows[0]["fallback"]
    assert list(winners) == ["a"] * 3


def test_paired_intervals_preserve_reselection_and_missing_values():
    selected, default = np.array(["b", "a", "b"]), np.array(["a"] * 3)
    rates = {"a": np.array([.1, .3, .4]), "b": np.array([.4, .6, .7])}
    row = summary.contrast(rates, selected, default)
    assert row["diff"] == pytest.approx(.3)
    assert row["diff_lo"] == pytest.approx(.3)
    assert row["reselect_mean"] == pytest.approx(.15)
    assert row["reselect_lo"] < .01
    rates["b"] = None
    assert summary.contrast(rates, selected, default)["diff"] is None
    # If the realized choices have no missing data, keep the fixed interval.
    selected[0] = "a"
    row = summary.contrast(rates, selected, default)
    assert row["diff"] == 0 and row["reselect_lo"] is None


def test_checked_trial_rejects_noncanonical_or_unpaired_data():
    case, split, start = task = summary.study.schedule()[0]
    method = summary.PLAN["methods"][0]
    hashes = {(case, split, start): "1" * 64}

    def sample(h, p):
        text = io.StringIO()
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(summary.study.FIELDS)
        writer.writerow([case, method, split, start, h, p, "ok", .2, .1, 90., 0, 0])
        return text.getvalue().encode()
    with pytest.raises(ValueError, match="unpaired"):
        next(summary.read_block(sample("0"*64, .2), task, hashes))
    with pytest.raises(ValueError, match="canonical"):
        next(summary.read_block(sample("1"*64, "0.200"), task, hashes))
    with pytest.raises(ValueError, match="missing"):
        list(summary.read_block(sample("1"*64, .2), task, hashes))


def test_archive_redacts_worker_and_checks_metadata():
    task = summary.study.schedule()[0]
    meta = dict(task=list(task), mode="equal", source="code", sha256="hash",
                python="3.11.18", packages=summary.PACKAGES, host="worker")
    clean = summary.metadata(json.dumps(meta).encode(), task, "code", "hash", True)
    assert json.loads(clean)["host"] == "withheld"
    assert summary.metadata(clean, task, "code", "hash", False) == clean
    with pytest.raises(ValueError):
        summary.metadata(json.dumps(meta).encode(), task, "code", "hash", False)
    with pytest.raises(ValueError):
        summary.metadata(json.dumps(dict(meta, secret="junk")).encode(), task, "code", "hash", True)
