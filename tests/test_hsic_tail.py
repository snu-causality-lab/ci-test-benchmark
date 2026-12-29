import math

import pytest

from extension import hsic_tail as study


def test_gamma_shape_one_keeps_small_probabilities():
    a, b = study.tails(100, 1, 1)
    assert a == 0. and math.isclose(b, math.exp(-100), rel_tol=1e-13, abs_tol=0.)
    assert len(study.GRID) == 45 and len(study.POSITIVE) == 16
    assert sum(t["split"] == "training" for t in study.schedule()) == 24


@pytest.mark.parametrize("index", [0, 24])
def test_calculator_matches_registered_adapter(index):
    pytest.importorskip("causallearn")
    t = study.schedule()[index]
    _, data = study.size.population(t)
    for pair in ((0, 2), (4, 12)):
        stat, shape, scale, old, sf = study.fit(data, *pair)
        assert study.original.marginal(data, t["graph_id"], pair) == old
        assert (old <= .05) == (sf <= .05)


def test_same_positive_grid_has_original_selection_and_paired_intervals():
    import numpy as np
    from extension import hsic_tail_summary as report, hsic_reselect as old
    rng = np.random.default_rng(19)
    train, test = rng.random((17, 24)), rng.random((17, 48))
    methods = {key: rng.random(48) for key in report.KEYS}
    new, diff = report.compare_grid(train[:-1], test[:-1], methods, study.POSITIVE, "positive")
    original, before = old.analyze(train, test, methods, positive_only=True)
    for a, b in zip(new, original, strict=True):
        assert (a["selected"], a["count"]) == (b["selected"], b["count"])
    for a, b in zip(diff, before, strict=True):
        for k in ("difference", "difference_simultaneous_lo", "difference_simultaneous_hi"):
            assert a[k] == pytest.approx(b[k], abs=1e-14)
