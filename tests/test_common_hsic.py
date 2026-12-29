from copy import deepcopy
import json

import numpy as np
import pytest

from extension import common_hsic as study, common_hsic_summary as summary


def test_only_non_kci_shards_are_scheduled_once():
    tasks = study.schedule()
    assert len(tasks) == len(set(i for i, _ in tasks)) == 720
    assert {task["method"] for _, task in tasks} == set(study.PLAN["rerun"])
    assert all(task["method"] != study.PLAN["marginal"] for _, task in tasks)


@pytest.mark.parametrize("method", study.PLAN["rerun"])
def test_shared_marginal_uses_raw_endpoints_without_changing_conditional_calls(method):
    x = np.random.default_rng(81).normal(size=(30, 4))
    seen = []

    def record(adapter, a, b, z, rng):
        seen.append((adapter, a, b, z, rng.random()))
        return .001 if not z.shape[1] else .8

    outcome = study.search(x, method, 13, .05, test=record)
    assert outcome["status"] == "ok"
    observed = list(seen)
    seen.clear()
    baseline = study.ng.search(x, method, 13, .05, test=record)
    assert outcome["trace"] == baseline["trace"]
    for (i, j, z, _), actual, reference in zip(outcome["trace"], observed, seen, strict=True):
        if not z:
            assert actual[0] == "kci_causal_learn"
            np.testing.assert_array_equal(actual[1], x[:, i])
            np.testing.assert_array_equal(actual[2], x[:, j])
        else:
            assert actual[0] == reference[0]
            for a, b in zip(actual[1:], reference[1:], strict=True):
                np.testing.assert_array_equal(a, b)


def test_check_requires_common_first_step_and_stable_overlapping_queries():
    row = dict(status="ok", alpha=.05, trace=[[0, 1, [], .01], [0, 1, [2], .05]])
    old = deepcopy(row)
    old["trace"][0][-1] = .04
    assert summary.check_swap(old, row, row) == (1, 1)
    for i in range(2):
        wrong = deepcopy(row)
        wrong["trace"][i][-1] += 1e-14 if i else .01
        with pytest.raises(ValueError, match="changed p-value"):
            summary.check_swap(old, wrong, row)
    with pytest.raises(ValueError, match="wrong marginal"):
        summary.check_swap(old, dict(row, trace=row["trace"][1:]), row)


def test_edge_loss_is_scored_at_the_first_separator_only():
    x = np.ones((4, 3))
    method = "fisher_z"
    p = iter((.2, .01, .01, .2, .01))
    row = study.search(x, method, 1, .05, test=lambda *_: next(p))
    row = json.loads(json.dumps(row))  # replay consumes archived JSON
    result = summary.trial(dict(nodes=3), row, ({(0, 1), (0, 2), (1, 2)}, set()), {})
    assert (result["lost_at_0"], result["lost_at_1"], result["retained"]) == (1, 1, 1)
