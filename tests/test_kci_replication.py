"""Replicates must be fresh and compared in pairs."""

import numpy as np
import pytest

from extension import challenge, kci_dimension as grid, kci_replication as replica
from extension.kci_replication_summary import estimate


def test_frozen_replication_schedule():
    schedule = replica.schedule()
    assert len(schedule) == len(set(schedule)) == 200
    i, split, start = schedule[0]
    x = challenge.draw(challenge.PLAN["cases"][i], split, start, seed=replica.PLAN["seed"])[0]
    assert not np.array_equal(x, grid.dataset(i, split, start)[0])
    assert not np.array_equal(x, grid.dataset(i, "dev_null", start)[0])
    assert len(replica.PLAN["methods"]) == 5


def test_paired_estimates_failures_and_ties():
    index = np.array([[0, 0], [1, 1]])
    base = np.array([.05, .8])
    result = estimate(np.array([.5, .01]), base, index)
    assert result["rate"] == .5 and result["diff"] == 0
    assert result["diff_lo"] == pytest.approx(-.95)
    assert result["diff_hi"] == pytest.approx(.95)
    result = estimate(np.array([np.nan, .01]), base, index)
    assert result["completed"] == 1 and result["diff"] is None
    assert result["worst_low"] == .5 and result["worst_high"] == 1
    result = estimate(np.array([np.nan, np.nan]), base, index)
    assert result["rate_lo"] is result["rate"] is result["diff_hi"] is None
