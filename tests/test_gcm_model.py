import numpy as np
import pytest

from extension import gcm_model as model


def test_prediction_candidates_only_use_training_data():
    rng = np.random.default_rng(390)
    z = rng.normal(size=(50, 6))
    y = rng.normal(size=(50, 2))
    val = np.arange(10)
    initial = model.fit(z, y, val)
    z[val[1:]] += 200.
    y[val] *= -100.
    changed = model.fit(z, y, val)
    assert len(initial) == len(changed) == 17
    for j in initial:
        np.testing.assert_allclose(changed[j][0], initial[j][0], atol=1e-10)


def test_selection_uses_independent_endpoints_and_manifest_tie_order():
    mse = np.ones((17, 2))
    mse[7:9, 0], mse[13:, 1] = .5, .6
    assert model.choose(mse) == dict(median=(0, 0), kernel=(7, 0), lasso=(12, 13), combined=(7, 13))
    mse[14, 0] = np.nan
    with pytest.raises(ValueError):
        model.choose(mse)


def test_matches_penalty_only_and_independent_validation():
    from extension.gcm_model_summary import independent

    assert len(model.schedule()) == 150
    data = model.prior.prior.draws.draw(0, 0, 20)[0]
    old, chosen, original_losses = model.prior.evaluate(*data, 0)
    losses, choices = model.evaluate(*data, 0)
    np.testing.assert_allclose(losses[:4], original_losses, atol=1e-10, rtol=0)
    assert choices["median"][:2] == chosen
    assert choices["median"][2] == pytest.approx(old, abs=1e-10)
    independent(20, 0, losses, choices)
    losses[-1, 0] += 1.
    with pytest.raises(ValueError):
        independent(20, 0, losses, choices)


def test_check_trial_fields_and_failure_handling():
    from extension.gcm_model_summary import parse, simultaneous

    key = 20, 1, 1
    row = dict(zip(model.HEADER, map(str, model.trial(*key)), strict=True))
    prior = dict(zip(model.prior.HEADER, map(str, model.prior.trial(*key)), strict=True))
    results, _, status = parse(row, key, prior)
    assert status == "ok" and set(results) == set(model.GROUPS)
    for changed in (dict(row, data_sha256="unknown"), dict(row, fold_seed="0"), dict(row, lasso_x="-1")):
        with pytest.raises(ValueError):
            parse(changed, key, prior)
    failed = dict(row, status="ValueError")
    failed.update({k: "" for k in (*model.LOSSES, *model.RESULTS)})
    assert np.isnan(parse(failed, key, prior)[0]["combined"][-1])
    assert simultaneous(dict(failures=1)) == (None, None)
