"""Check the fixed bank, marginal comparison and shared graph resampling."""
from itertools import combinations

import numpy as np
import pytest

from extension import graph_marginal as study


def test_hsic_order_threshold_and_tolerance():
    reference = {}
    r = dict(status="ok", trace=[[i, j, [], .05] for i, j in combinations(range(3), 2)])
    assert study.match_hsic(reference, r, 3) == 0
    assert len(reference) == 3
    for p in (.05+1e-14, .02, None):
        r["trace"][0][3] = p
        with pytest.raises(ValueError, match="HSIC"):
            study.match_hsic(reference, r, 3)
    r["trace"][0][3] = .05
    with pytest.raises(ValueError, match="HSIC"):
        study.match_hsic(reference, dict(r, trace=r["trace"][::-1]), 3)
    with pytest.raises(ValueError, match="HSIC"):
        study.match_hsic(reference, dict(r, trace=r["trace"][:-1]), 3)


def test_true_marginal_connectivity_checked_independently_of_hsic():
    arcs = [[0, 1, .8], [0, 2, .8]]
    study.check_bank(arcs, [(1, 2, (0,), (0,))])
    with pytest.raises(ValueError, match="d-separation"):
        study.check_bank(arcs, [(1, 3, (0,), ())])
    with pytest.raises(ValueError, match="d-separation"):
        study.check_bank(arcs, [(0, 1, (2,), ())])


def test_screening_uses_the_same_cutoff_and_includes_boundary():
    p = np.ones((4, len(study.METHODS)))
    p[:, study.METHODS.index(study.study.MEDIAN)] = [.01, .05, .08, .04]
    p[:, study.METHODS.index("kci_causal_learn")] = [.2, .05, .03, .6]
    hsic = np.array([.05, .08, .01, .11])
    a, b, c = study.counts(p, hsic, .05)
    assert (a["scheduled"], b["scheduled"], c["scheduled"]) == (4, 2, 2)
    assert (a[study.IGNORE], b[study.IGNORE], c[study.IGNORE]) == (2, 2, 0)
    assert (a[study.study.MEDIAN], b[study.study.MEDIAN], c[study.study.MEDIAN]) == (3, 1, 2)
    assert (b["left_only_0"], b["right_only_0"]) == (1, 1)
    assert (c["left_only_0"], c["right_only_0"]) == (1, 0)
    a, b, c = study.counts(p, hsic, .10)
    assert b["scheduled"] == 3 and b[study.study.MEDIAN] == 3
    with pytest.raises(ValueError, match="fixed response"):
        study.counts(p*np.nan, hsic, .05)


def test_pooled_ratios_keep_zero_support_graphs_and_resample_the_denominator(monkeypatch):
    strata = {0: "sparse", 1: "sparse", 2: "dense", 3: "dense"}
    draws = np.array([[0, 1, 2, 3], [0, 0, 2, 2], [1, 1, 3, 3]])
    monkeypatch.setattr(study.scores, "design", lambda: (strata, draws))
    monkeypatch.setattr(study, "TOTAL", 8)
    rows = []
    for w in study.OMEGA:
        for alpha in study.ALPHA:
            for g in strata:
                p = np.ones((2, len(study.METHODS)))
                if g == 0:
                    p[:, study.METHODS.index(study.study.MEDIAN)] = 0.
                hsic = np.array([0., 0.]) if g == 0 else np.array([.3, 0.])
                rows.extend(dict(r, graph_id=g, density=strata[g], omega=w, alpha=alpha)
                            for r in study.counts(p, hsic, alpha))
    result = study.analyze(rows[::-1])
    assert len(result["rates"]) == 132 and len(result["contrasts"]) == 60
    row = next(r for r in result["contrasts"] if r["left"] == study.study.MEDIAN and r["subset"] == "flagged")
    assert row["difference"] == .4 and row["left_only"] == 2
    assert row["simultaneous_lo"] < .4 < row["simultaneous_hi"]
    with pytest.raises(ValueError, match="duplicate"):
        study.analyze(rows + [rows[0]])


def test_wrong_archive_rejected_before_replay(tmp_path):
    (tmp_path/"graph-queries-v2.12.0.tar.gz").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="wrong archive"):
        study.load(tmp_path)
