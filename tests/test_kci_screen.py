"""Regression checks for complete roster selection and paired sign analysis."""

import csv

import numpy as np
import pytest

from ci_benchmark.runner import seed_for
from extension import kci_screen as study, kci_screen_summary as summary


def test_all_grid_candidates_and_sign_pairs():
    with study.RATES.open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert study.screen(rows) == {
        "broad_1_gamma": 9, "broad_1_spectral": 8,
        "balanced_1_gamma": 18, "balanced_1_spectral": 16,
        "balanced_wide_1_gamma": 12, "balanced_wide_1_spectral": 10,
    }
    assert study.schedule() == list(range(0, 2000, 40))
    assert set(study.PLAN["methods"]) & set(study.BASE["methods"]) == {
        "balanced_1_gamma", "balanced_wide_1_gamma"}


def test_screen_requires_all_40_cells_and_includes_both_boundaries():
    rows = [dict(case="3", family="linear", n="256", dz="100", method=m, split="null",
                 scheduled="240", completed="240", native_rejected=k, native_rate=k/240)
            for m, k in zip(study.controls.study.PLAN["methods"], [5, 6, 18, 19] + [12]*36, strict=True)]
    selected = study.screen([*rows, dict(rows[0], split="local_3")])
    assert [row["method"] in selected for row in rows[:4]] == [False, True, True, False]
    for invalid in (rows[1:], rows + [rows[0]], [dict(rows[0], completed="239"), *rows[1:]],
                    [dict(rows[0], dz="50"), *rows[1:]], [dict(rows[0], native_rate=.9), *rows[1:]]):
        with pytest.raises(ValueError):
            study.screen(invalid)


def test_incomplete_calls_neither_qualify_nor_generate_paired_intervals():
    a = np.ones(40)
    a[0] = .05
    b = a.copy()
    b[1:3] = .01
    assert summary.in_band(a) and summary.in_band(b)
    ix = np.arange(40)[None, :]
    assert summary.difference(b, a, ix)["diff"] == .05
    b[-1] = np.nan
    assert not summary.in_band(b)
    assert summary.difference(b, a, ix)["diff"] is None


def test_independent_probes_cover_both_null_approximations(monkeypatch):
    monkeypatch.setattr(summary, "N", 3)
    monkeypatch.setattr(summary, "BASE", dict(study.BASE, n=24, dz=4))
    monkeypatch.setitem(summary.GRID, "spectral_draws", 19)
    values = {(i, m): [] for i in (0, 1) for m in study.PLAN["methods"]}
    hashes = {}
    for i in (0, 1):
        for rep in range(3):
            data = summary.observations(summary.BASE, study.BASE["cases"][i], "null", rep)
            hashes[i, "null", rep] = summary.matrix_digest(data)
            seed = seed_for(summary.BASE["seed"], i, "null", rep)
            for m in study.PLAN["methods"]:
                values[i, m].append(study.controls.evaluate(m, *data, seed))
    assert summary.probes(values, hashes) == 36
    values[0, "broad_1_spectral"][0] = -1
    with pytest.raises(ValueError, match="p-value changed"):
        summary.probes(values, hashes)
