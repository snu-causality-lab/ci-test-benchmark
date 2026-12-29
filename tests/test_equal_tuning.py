import json

import numpy as np
import pytest

from ci_benchmark.methods import run
from ci_benchmark.runner import seed_for
from extension import challenge, equal_tuning as study, kci_dimension


def test_equal_budget_covers_every_trial_once():
    jobs = study.schedule()
    assert len(jobs) == len(set(jobs)) == 152
    assert len(jobs) * study.PLAN["block"] * len(study.PLAN["methods"]) == 145920
    grid = json.loads((study.ROOT / "suites/budget-scale.json").read_bytes())["grid"]
    for group, names in study.PLAN["groups"].items():
        assert len(names) == 4
        assert [study.SETTINGS[m] for m in names] == [(group, v) for v in grid[group]]
    for case in study.PLAN["cases"]:
        for split, count in study.PLAN["counts"].items():
            assert sorted(j for i, s, j in jobs if (i, s) == (case, split)) == list(range(0, count, 80))


@pytest.mark.parametrize("split", ["dev_null", "reference", "local_3"])
def test_preserve_draws_across_tuning_studies(split):
    original = kci_dimension.dataset(2, split, 0)
    fresh = study.dataset(2, split, 0)
    for old, new in zip(original, fresh, strict=True):
        np.testing.assert_array_equal(old, new)
    assert not np.array_equal(study.dataset(2, "null", 0)[0], study.dataset(2, "dev_null", 0)[0])


def test_preserve_original_defaults_and_feature_randomness():
    pytest.importorskip("causallearn")
    from importlib.metadata import version
    if version("causal-learn") != study.PLAN["versions"]["packages"]["causal-learn"]:
        pytest.skip("Requires the 0.1.4.8 port")
    data = study.dataset(0, "null", 0)
    for method, legacy in (("rcot_100", "rcot_causal_learn"), ("gcm_krr_0.001", "gcm_krr"),
                           ("cl_empirical", "kci_causal_learn")):
        seed = seed_for(challenge.PLAN["seed"], legacy, "linear", 256, "null", 0)
        value = run(legacy, *data, np.random.default_rng(seed))
        assert study.evaluate(0, "null", 0, method, data) == pytest.approx(value, abs=1e-12, rel=0)


def test_invalid_p_values_and_exceptions_remain_scheduled(monkeypatch):
    monkeypatch.setitem(study.PLAN, "block", 2)

    def broken(case, split, rep, method, data):
        if rep:
            raise ArithmeticError("fixture")
        return float("nan")

    monkeypatch.setattr(study, "evaluate", broken)
    rows = [dict(zip(study.FIELDS, row, strict=True)) for row in study.worker((0, "null", 0, "rcot_25"))]
    assert [r["status"] for r in rows] == ["FloatingPointError", "ArithmeticError"]
    assert all(r["p"] is None and r["cpu_s"] >= 0 and r["wall_s"] >= 0 for r in rows)
