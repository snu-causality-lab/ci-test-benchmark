import csv
import gzip

import numpy as np
import pytest

from ci_benchmark.runner import data_digest
from extension import binary_sign as study
from extension import binary_sign_summary as summary


def test_binary_design_replays_the_fresh_positive_arm_and_preserves_pairing():
    assert list(study.schedule()) == list(range(0, 2000, 100))
    original = study.challenge.draw(("binary", 256, 6), "null", 1, seed=study.PLAN["seed"])
    arms = [study.draw(design, 1) for design in study.PLAN["cases"]]
    for j in (0, 1, 2):
        np.testing.assert_array_equal(arms[0][j], original[j])
    np.testing.assert_array_equal(arms[0][0], arms[1][0])
    np.testing.assert_array_equal(arms[0][2], arms[1][2])
    assert not np.array_equal(arms[0][1], arms[1][1])
    for (x, y, z, types), design in zip(arms, study.PLAN["cases"], strict=True):
        assert types == ("nominal",) * 8
        assert data_digest(x, y, z) == data_digest(*summary.reconstruct(design, 1))
        got = study.evaluate("fisher_none", x, y, z, types, None)
        assert got == pytest.approx(summary.marginal(x, y), abs=1e-12)


def test_declared_types_and_repeated_method_seed(monkeypatch):
    seen = []

    def observe(method, x, y, z, rng, **kwargs):
        seen.append((method, rng.random(), kwargs))
        return .3

    monkeypatch.setattr(study, "run", observe)
    for method in study.PLAN["methods"][:-1]:
        for design in study.PLAN["cases"]:
            rng = np.random.default_rng(study.method_seed(method, 3))
            study.evaluate(method, *study.draw(design, 3), rng)
        assert seen[-1] == seen[-2]
        expected = {} if method.startswith("g2_") else {"column_types": ("nominal",) * 8}
        assert seen[-1][-1] == expected


def test_contrasts_respect_pairing_and_withhold_missing_calls():
    ix = np.array([[0, 0, 0], [1, 1, 1]])
    x = np.array([.05, .7, .03])
    y = np.array([.2, .04, .8])
    result = summary.paired(x, y, ix)
    assert result["reinforcement_only"] == 2 and result["cancellation_only"] == 1
    assert result["diff"] == pytest.approx(1 / 3)
    assert result["diff_lo"] == pytest.approx(-.95) and result["diff_hi"] == pytest.approx(.95)
    y[1] = np.nan
    result = summary.paired(x, y, ix)
    assert result["complete_pairs"] == 2 and result["diff"] is None


def test_aggregate_archive_reproduces_tables_and_rejects_identifiers(tmp_path, monkeypatch):
    monkeypatch.setitem(study.PLAN, "replicates", 1)
    monkeypatch.setitem(study.PLAN, "block", 1)
    monkeypatch.setitem(study.PLAN, "bootstrap", 5)
    raw = tmp_path / "raw"
    raw.mkdir()
    source = study.source()
    trials = []
    for design in study.PLAN["cases"]:
        x, y, z, types = study.draw(design, 0)
        for method in study.PLAN["methods"]:
            seed = study.method_seed(method, 0)
            if method in ("fisher_none", "g2_stratified_asymptotic"):
                p = study.evaluate(method, x, y, z, types, np.random.default_rng(seed))
            else:
                p = .5
            trials.append([0, design, method, seed, data_digest(x, y, z), "ok", p, .001, .001, 90, 0,
                           source, "3.11.18", "1.26.4", "1.12.0", "1.8.0", "1.6.0"])

    def store():
        with (raw / "0000.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(study.FIELDS)
            writer.writerows(trials)

    store()
    first, second = tmp_path / "first", tmp_path / "second"
    summary.summarize(raw, first)
    summary.summarize(first / "trials.csv.gz", second)
    for path in first.iterdir():
        assert path.read_bytes() == (second / path.name).read_bytes()
    with gzip.open(first / "trials.csv.gz", "rt") as stream:
        assert len(list(csv.DictReader(stream))) == 10
    trials[0][-2] = "do-not-release"
    store()
    with pytest.raises(ValueError, match="version"):
        summary.summarize(raw, tmp_path / "bad")
    trials[0] = trials[1]
    store()
    with pytest.raises(ValueError, match="duplicate"):
        summary.summarize(raw, tmp_path / "repeated")
