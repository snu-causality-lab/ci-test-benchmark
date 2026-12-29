"""Regression checks for matching across signs and paired GCM comparisons."""

import numpy as np
import pytest

from extension import sign_extension as study
from extension import sign_extension_summary as summary


def test_schedule_preserves_draws_and_both_signs(monkeypatch):
    tasks = study.schedule()
    assert len(tasks) == len(set(tasks)) == 100
    assert tasks[0] == ("null", 0) and tasks[-1] == ("local_3", 1960)
    monkeypatch.setitem(study.PLAN, "seed", 0)
    with pytest.raises(ValueError, match="paired design"):
        study.schedule()


def test_invocation_rewinds_method_randomness_and_preserves_failures(monkeypatch):
    def draw(i, split, rep):
        return np.arange(6.), np.arange(6.) - i, np.ones((6, 1))

    def procedure(method, x, y, z, rng):
        if y[0] == -1:
            raise FloatingPointError("test")
        return rng.random()

    monkeypatch.setattr(study.controls, "draw", draw)
    monkeypatch.setattr(study, "run", procedure)
    monkeypatch.setitem(study.PLAN, "block", 2)
    state = np.random.get_state()
    try:
        rows = [dict(zip(study.HEADER, row, strict=True)) for row in study.worker(("null", 0, "gcm_linear"))]
    finally:
        np.random.set_state(state)
    assert [row["case"] for row in rows] == [0, 1, 1, 0]
    assert rows[0]["method_seed"] == rows[1]["method_seed"] != rows[2]["method_seed"]
    assert rows[0]["data_sha256"] != rows[1]["data_sha256"]
    assert rows[1]["p"] is None and rows[1]["status"] == "FloatingPointError"
    assert rows[3]["p"] == np.random.default_rng(rows[2]["method_seed"]).random()


def test_paired_differences_and_signed_interaction():
    a = np.array([.05, .02, .3, .1])
    b = np.array([.1, .1, .02, .3])
    ix = np.array([[0, 1, 2, 3], [2, 2, 2, 2]])
    d = summary.contrast((a, b), ix)
    assert (d["left_only"], d["right_only"], d["diff"]) == (2, 1, .25)
    np.testing.assert_allclose((d["diff_lo"], d["diff_hi"]), [-.96875, .21875])
    interaction = summary.contrast((a, b, b, a), ix)
    assert interaction["diff"] == .5 and interaction["left_only"] is None
    assert summary.contrast((a, a), ix)["discordance_upper"] == pytest.approx(1 - .05**.25)
    b[2] = np.nan
    assert summary.contrast((a, b), ix)["diff"] is None
    assert summary.contrast((a, a, b, a), ix)["diff"] is None


def test_raw_checks_reject_duplicates_wrong_data_or_seed():
    row = dict(case="0", method="gcm_krr", split="null", rep="3", status="ok", p=".2",
               data_sha256="correct", method_seed=str(study.method_seed("gcm_krr", "null", 3)),
               wall_s=".01", cpu_s=".01", peak_mib="120", warnings="1", convergence="0")
    expected = {(0, "gcm_krr", 3)}
    hashes = {(0, "null", 3): "correct"}
    for field in ("data_sha256", "method_seed"):
        with pytest.raises(ValueError):
            summary.trial(dict(row, **{field: "123"}), "null", expected.copy(), hashes)
    assert summary.trial(row, "null", expected, hashes)[0] == .2
    with pytest.raises(ValueError, match="duplicate"):
        summary.trial(row, "null", expected, hashes)


def test_reject_overwrite(tmp_path):
    with pytest.raises(ValueError, match="fresh"):
        summary.summarize(tmp_path / "new", tmp_path / "old", tmp_path)
