"""Traceable subsets of fitted-network nulls and paired marginal diagnostics."""
import numpy as np
import pytest

from extension import network_adjustment as study


def test_marginal_connection_and_conditional_null():
    # Conditioning on a common parent blocks a trek. A collider closes one marginally.
    edges = [(0, 1), (0, 2), (1, 3), (4, 3)]
    assert study.connected(edges, 1, 2, (0,))
    assert not study.connected(edges, 1, 4, (0,))
    assert not study.connected(edges, 1, 4, ())
    with pytest.raises(ValueError, match="null"):
        study.connected(edges, 1, 4, (3,))


def test_endpoint_statistics_without_conditioning():
    x = np.array([0, 0, 1, 1])
    y = np.array([[1, 1, 2, 2], [1, 2, 1, 2]])
    assert np.allclose(study.statistics(x, y, "cc"), [1, 0])
    assert np.allclose(study.statistics(x, y, "nc"), [1, 0])
    same, independent = study.statistics(x, y, "nn")
    assert np.isclose(same-independent, 4*np.log(2))
    for pair in ("cc", "nn", "cn", "nc"):
        assert study.permutation(np.ones(4), y[0], pair, 2) == 1
        assert study.permutation(x, y[0], pair, 2) == study.permutation(x, y[0], pair, 2)
    assert study.permutation(y[0], x, "cn", 4) == study.permutation(x, y[0], "nc", 4)


def test_ties_and_reused_draws():
    # Two singleton categories have equal G² under every permutation.
    assert study.permutation(np.arange(2), np.arange(2), "nn", 1) == 1
    x = np.arange(80)
    assert study.permutation(x, -x, "cc", 1) == 1/(study.REPEATS+1)
    assert study.seed("child", 100, 4, 2, 5) != study.seed("child", 100, 5, 2, 5)


def test_paired_bounds_and_repeated_dataset_resampling():
    ci = np.array([[.05, .9], [np.nan, .8]])
    ignored = np.array([[.2, .1], [.01, .05]])
    draws = np.array([[0, 0], [1, 1], [0, 1], [1, 0]])
    row = study.estimates(ci, ignored, draws)
    assert row["scheduled"] == 4 and row["valid"] == 3 and row["rejected"] == 1
    assert row["lower_bound"] == .25 and row["upper_bound"] == .5
    assert row["ignore_rejected"] == 2 and row["ignore_paired"] == 1
    assert row["ci_only"] == 1 and row["ignore_only"] == 1 and row["difference"] == 0
    assert row["difference_lo"] < 0 < row["difference_hi"]
    empty = study.estimates(ci[:, :0], ignored[:, :0], draws)
    assert empty["rate"] is None and empty["difference"] is None and empty["scheduled"] == 0
