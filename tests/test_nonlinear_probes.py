"""Small checks for query sampling, numerical comparisons and warning redaction."""

from importlib.metadata import PackageNotFoundError, version
import json
import warnings

import numpy as np
import pytest

from extension import nonlinear_probes as probes


def test_order_endpoints_once_per_distinct_successful_query():
    trace = [[0, 1, [], .1], [0, 2, [], .2], [1, 2, [], .3], [0, 1, [2], .4],
             [1, 2, [0], None]]
    assert list(probes.endpoints(trace)) == [trace[0], trace[2], trace[3]]


def test_warning_counts_are_redacted_and_exclude_reference_calls():
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        warnings.warn("`np.math` is a deprecated alias, /private/worker123", DeprecationWarning)
        warnings.warn("Convergence failed for worker123")
        warnings.warn("Unknown warning at /private/worker123")
    stats = probes.empty_counts()
    probes.record_warnings(stats, notices)
    assert stats["categories"] == {"DeprecationWarning": 1, "UserWarning": 2}
    assert stats["messages"] == {"numpy_math": 1, "convergence": 1, "other": 1}
    assert "worker123" not in json.dumps(stats)


@pytest.mark.parametrize("value", [.050000001, .049, float("nan"), -1.])
def test_check_rejects_changed_decision_large_difference_or_invalid_p(value):
    with pytest.raises(ValueError):
        probes.compare(.05, value)
    assert probes.compare(.05, .049999999) < 1e-7


@pytest.mark.parametrize("method", probes.ng.PLAN["methods"])
def test_direct_references_agree_for_empty_and_nonempty_conditioning_sets(method):
    if method in {"kci_causal_learn", "rcot_causal_learn"}:
        try:
            if any(version(k) != v for k, v in probes.ng.PINS.items()):
                pytest.skip("needs pinned scientific environment")
        except PackageNotFoundError:
            pytest.skip("needs pinned scientific environment")
    data = np.random.default_rng(721).standard_normal((64, 4))
    for z in ([], [2, 3]):
        x = probes.ng.layers.normal_scores(data) if method == "normal_score_fisher_z" else data
        adapter = "fisher_z" if method == "normal_score_fisher_z" else method
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            value = probes.ng.run(adapter, x[:, 0].copy(), x[:, 1].copy(), x[:, z], np.random.default_rng(5))
            expected = probes.reference(method, data[:, [0, 1, *z]], 5)
        assert probes.compare(value, expected) <= 1e-7
