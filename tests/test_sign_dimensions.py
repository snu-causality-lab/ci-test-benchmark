"""Checks for the paired sign study with increasing conditioning set size."""

import csv
import io

import numpy as np
import pytest

from ci_benchmark.runner import data_digest
from extension import sign_dimensions as study, sign_dimensions_summary as summary
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations


def test_design_and_archived_comparisons():
    assert study.schedule() == [(d, start) for d in (2, 3, 20, 50) for start in range(0, 2000, 40)]
    old, pairs = summary.previous()
    assert int(old["cl_median_xy", 0]["rejections"]) == 8
    assert pairs["balanced_wide_1_gamma"]["diff"] == .5285
    assert pairs["rcot_causal_learn"]["right_only"] > 0
    assert pairs["gcm_linear"]["discordance_upper"] < .0015
    assert pairs["fisher_all"]["left_only"] == 0


def test_original_endpoints_and_first_columns_are_identical_across_dimensions():
    for i, design in enumerate(study.PLAN["cases"]):
        original = observations(study.signs.PLAN, design, "null", 812)
        for d in study.PLAN["dimensions"]:
            data, label = study.draw(i, 812, d)
            assert label == matrix_digest(original)
            for got, expected in zip(data, (*original[:2], original[2][:, :d]), strict=True):
                np.testing.assert_array_equal(got, expected)
    (x, y, z), _ = study.draw(0, 812, 2)
    (u, v, w), _ = study.draw(1, 812, 2)
    np.testing.assert_array_equal(x, u)
    np.testing.assert_array_equal(z, w)
    np.testing.assert_allclose(y - v, z[:, 1], rtol=0, atol=1e-14)
    with pytest.raises(ValueError, match="bad coordinate"):
        study.draw(0, 0, 1)


def test_reject_changed_inputs_and_methods(monkeypatch):
    monkeypatch.setitem(study.PLAN, "methods", study.PLAN["methods"][:-1])
    with pytest.raises(ValueError, match="configurations"):
        study.schedule()


def test_invalid_trial_cannot_be_packed(monkeypatch):
    monkeypatch.setitem(study.PLAN, "block", 1)
    monkeypatch.setitem(study.PLAN, "methods", ["fisher_all"])
    full, small, rows = {}, {2: {}}, []
    for i in (0, 1):
        data, original = study.draw(i, 0, 2)
        full[i, 0] = original
        small[2][i, "null", 0] = data_digest(*data)
        seed = study.signs.method_seed("fisher_all", "null", 0)
        rows.append([i, "fisher_all", "null", 0, data_digest(*data), .3, "ok", .1, .1, 25., 0, 0, seed, 2, original])

    def read(records):
        stream = io.StringIO()
        csv.writer(stream, lineterminator="\n").writerows([study.HEADER, *records])
        return list(summary.read_block(stream.getvalue().encode(), (2, 0), full, small))

    assert len(read(rows)) == 2
    with pytest.raises(ValueError, match="missing trial"):
        read(rows[:1])
    with pytest.raises(ValueError, match="repeated call"):
        read(rows * 2)
    for column, value, reason in ((4, "0"*64, "data differ"), (12, 42, "seed"),
                                  (13, 20, "dimension"), (14, "0"*64, "wrong original")):
        changed = rows[0].copy()
        changed[column] = value
        with pytest.raises(ValueError, match=reason):
            read([changed, rows[1]])


def test_paired_changes_and_missing_answers(monkeypatch):
    old, pairs = summary.previous()
    monkeypatch.setitem(study.PLAN, "bootstrap", 10)
    monkeypatch.setattr(summary, "N", 4)
    streams, costs = {}, {}
    for d in study.PLAN["dimensions"]:
        for m in study.PLAN["methods"]:
            for i in (0, 1):
                streams[d, i, m] = np.array([.1, .1, .1, .1])
                costs[d, i, m] = [[.1, .1, 50, 0, 0]] * 4
    streams[2, 1, "gcm_krr"][0] = .05
    streams[3, 1, "gcm_krr"][:3] = .01
    streams[20, 0, "gcm_krr"][0] = np.nan
    monkeypatch.setattr(summary, "previous", lambda: (old, pairs))
    rates, contrasts = summary.analyze(streams, costs)
    lookup = {(r["dz"], r["contrast"]): r for r in contrasts if r["method"] == "gcm_krr"}
    assert lookup[2, "sign"]["diff"] == .25
    assert lookup[3, "sign"]["diff"] == .75
    assert lookup[3, "sign_minus_d2"]["diff"] == .5
    assert lookup[20, "sign_minus_d2"]["diff"] is None
    assert lookup[20, "sign"]["complete_pairs"] == 3
    row = next(r for r in rates if r["dz"] == 20 and r["case"] == 0 and r["method"] == "gcm_krr")
    assert row["failures"] == 1 and row["worst_high"] == .25


def test_figure_shows_all_seventy_null_rates():
    from xml.etree import ElementTree
    from extension.plot_sign_dimensions import RESULTS, render

    figure = render(RESULTS / "rates.csv")
    assert figure == (RESULTS / "rates.svg").read_text()
    root = ElementTree.fromstring(figure)
    cells = [r for r in root.iter("{http://www.w3.org/2000/svg}rect") if r.get("width") == "80"]
    assert len(cells) == 70
