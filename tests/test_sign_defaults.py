"""Pairing and failure checks for the GFCM and FFCI sign comparison."""

import csv
import io

import numpy as np
import pytest

from extension import sign_defaults as study, sign_defaults_summary as summary
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations


def test_frozen_tasks_and_endpoints_match_the_original():
    assert study.schedule() == [(d, r) for d in (2, 3, 20, 50, 100) for r in range(0, 2000, 40)]
    for i, design in enumerate(study.PLAN["cases"]):
        original = observations(study.prior.signs.PLAN, design, "null", 102)
        for d in study.PLAN["dimensions"]:
            data, tag = study.draw(i, 102, d)
            assert tag == matrix_digest(original)
            assert matrix_digest(data) == matrix_digest((*original[:2], original[2][:, :d]))


def test_release_criterion_is_strict_above_ten_and_inclusive_at_band_edges():
    def cell(k):
        return dict(rate=k / 2000, failures=0)
    assert summary.criterion(cell(50), cell(201))
    assert summary.criterion(cell(150), cell(201))
    assert not summary.criterion(cell(151), cell(201))
    assert not summary.criterion(cell(100), cell(200))
    assert summary.criterion(dict(rate=.05, failures=1), cell(300)) is None


def test_seeds_and_columns_are_paired_and_failures_are_retained(monkeypatch):
    monkeypatch.setitem(study.PLAN, "block", 1)
    seen = []

    def method(name, x, y, z, rng, *, column_types):
        seen.append((name, int(rng.integers(2**32)), column_types))
        if name == "ffci_tetrad":
            raise ValueError("example")
        return .05

    monkeypatch.setattr(study, "run", method)
    rows = [row for name in study.PLAN["methods"] for row in study.worker((100, 0, name))]
    assert seen[0] == seen[1] and seen[2] == seen[3] and seen[0][1] != seen[2][1]
    assert all(types == ("continuous",) * 102 for _, _, types in seen)
    full = {(i, 0): rows[i][4] for i in (0, 1)}
    hashes = {100: {(i, "null", 0): rows[i][4] for i in (0, 1)}}

    def decode(records):
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows([study.HEADER, *records])
        return list(summary.read_block(buf.getvalue().encode(), (100, 0), full, hashes))

    trials = decode(rows)
    assert trials[0][2] == .05 and np.isnan(trials[2][2]) and trials[2][4] == "ValueError"
    with pytest.raises(ValueError, match="missing trial"):
        decode(rows[:-1])
    with pytest.raises(ValueError, match="repeated call"):
        decode(rows + rows)
    for index in (4, 12, 14):
        changed = list(rows[0])
        changed[index] = "0" * 64
        with pytest.raises(ValueError):
            decode([changed, *rows[1:]])


def test_contrast_uses_reinforcement_minus_cancellation_and_omits_failed_pairs(monkeypatch):
    monkeypatch.setitem(study.PLAN, "bootstrap", 10)
    monkeypatch.setattr(summary, "N", 4)
    values, costs = {}, {}
    for d in study.PLAN["dimensions"]:
        for m in study.PLAN["methods"]:
            for i in (0, 1):
                values[d, i, m] = np.ones(4)
                costs[d, i, m] = [[1., 1., 50., 0, 0]] * 4
    values[2, 1, "gfcm_author"][:2] = .05
    values[100, 0, "ffci_tetrad"][0] = np.nan
    rates, pairs = summary.analyze(values, costs)
    assert len(rates) == 20 and len(pairs) == 10
    assert pairs[0]["left_only"] == 2 and pairs[0]["diff"] == .5
    assert pairs[-1]["complete_pairs"] == 3 and pairs[-1]["diff"] is None
    assert pairs[-1]["in_band_then_above_10"] is None
    assert rates[-2]["worst_low"] == 0 and rates[-2]["worst_high"] == .25


def test_bad_archive_rejected_before_replay(tmp_path):
    path = tmp_path / "changed.tar.gz"
    path.write_bytes(b"not a release")
    with pytest.raises(ValueError, match="wrong dimension release"):
        summary.check_prior(path, {}, {})
    (tmp_path / "summary.json").write_text('{"archive_sha256":"0000"}')
    with pytest.raises(ValueError, match="wrong release"):
        summary.summarize(path, tmp_path / "new", verify=tmp_path)
