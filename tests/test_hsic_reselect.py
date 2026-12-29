"""Training-only choice and paired inference on the expanded HSIC grid."""
from itertools import product

import numpy as np
import pytest

from extension import hsic_reselect as study


def panel():
    train = np.zeros((17, 24))
    train[0] = train[1] = .5
    train[16] = np.tile([0., 1.], 12)
    evaluation = np.zeros((17, 48))
    evaluation[0] = np.tile([.25, .5], 24)
    evaluation[1] = 1.  # Choosing with evaluation data would prefer this row.
    evaluation[16] = evaluation[0] + .25
    keys = product(("rcot_25", "rcot_100", "gcm_krr", "kci_causal_learn"), (.05, .1))
    methods = {key: evaluation[0].copy() for key in keys}
    methods["gcm_krr", .1] = np.tile([0., .5, .75, .5], 12)
    return train, evaluation, methods


def test_training_ties_and_paired_reselection():
    train, evaluation, methods = panel()
    thresholds, contrasts = study.analyze(train, evaluation, methods)
    assert len(thresholds) == 17 and len(contrasts) == 8
    assert [r["alpha"] for r in thresholds if r["selected"]] == [.05]
    assert thresholds[0]["training_maximizers"] == 3
    assert thresholds[1]["count"] == 0
    assert sum(r["count"] for r in thresholds) == 4000
    # A stratified draw selects the last row iff more than half its entries are one.
    td = study.base.resamples(12, 1)
    switches = train[16, td].sum(axis=1) > 12
    assert thresholds[16]["count"] == switches.sum()
    assert thresholds[0]["tied_draws"] == 4000-switches.sum()
    assert thresholds[1]["maximizer_count"] == thresholds[0]["count"]
    assert thresholds[16]["frequency"] == switches.mean()
    by_key = {(r["method"], r["alpha"]): r for r in contrasts}
    assert set(by_key) == set(methods)
    same = by_key["rcot_25", .05]
    assert same["hsic_alpha"] == .05 and same["hsic_adj_f1"] == .375
    assert (same["wins"], same["ties"], same["losses"]) == (0, 48, 0)
    assert (same["difference_lo"], same["difference_hi"]) == pytest.approx((-.25, 0.), abs=1e-14)
    other = by_key["gcm_krr", .1]
    assert (other["wins"], other["ties"], other["losses"]) == (12, 24, 12)
    assert other["difference"] == .0625

    # Only two distinct contrasts exist here. Rebuild their joint band from
    # graph-level differences using the independently drawn evaluation indices.
    ed = study.base.resamples(24, 2)
    delta = methods["gcm_krr", .1] - evaluation[0]
    draws = np.array([-.25*switches, delta[ed].mean(axis=1)-.25*switches])
    se = draws.std(axis=1, ddof=1)
    z = (draws - np.array([[0.], [.0625]]))/se[:, None]
    critical = np.quantile(np.abs(z).max(axis=0), .95)
    for row, radius in zip((same, other), critical*se, strict=True):
        assert row["difference_simultaneous_lo"] == pytest.approx(row["difference"]-radius)
        assert row["difference_simultaneous_hi"] == pytest.approx(row["difference"]+radius)


def test_reject_missing_or_invalid_graph_scores():
    train, evaluation, methods = panel()
    with pytest.raises(ValueError):
        study.analyze(train[:-1], evaluation, methods)
    with pytest.raises(ValueError):
        study.analyze(train, evaluation[:, :-1], methods)
    with pytest.raises(ValueError):
        study.analyze(train, evaluation, {})
    for invalid in (np.full(48, np.nan), np.full(48, 1.1), np.zeros((1, 48))):
        methods["rcot_25", .05] = invalid
        with pytest.raises(ValueError):
            study.analyze(train, evaluation, methods)


def test_positive_sensitivity_excludes_zero_even_when_zero_wins():
    train, evaluation, methods = panel()
    train[-1] = 1.
    assert study.analyze(train, evaluation, methods)[0][-1]["selected"]
    rows, contrasts = study.analyze(train, evaluation, methods, positive_only=True)
    assert len(rows) == 16 and all(r["alpha"] > 0 for r in rows)
    assert rows[0]["count"] == 4000
    assert all(c["hsic_alpha"] == .05 for c in contrasts)
