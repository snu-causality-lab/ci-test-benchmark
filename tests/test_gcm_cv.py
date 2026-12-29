import numpy as np
import pytest

from ci_benchmark.methods import _gcm_krr
from extension import gcm_cv as study


def test_schedule_folds_and_endpoint_pairing():
    assert len(study.schedule()) == 150
    folds = study.folds(9, 256)
    assert [len(fold) for fold in folds] == [52, 51, 51, 51, 51]
    assert np.array_equal(np.sort(np.concatenate(folds)), np.arange(256))
    assert not np.array_equal(folds[0], study.folds(10, 256)[0])
    a, b = [study.prior.draws.draw(i, 9, 20)[0] for i in (0, 1)]
    first, second = (study.evaluate(*sample, 9) for sample in (a, b))
    np.testing.assert_array_equal(first[2][:, 0], second[2][:, 0])
    assert first[1][0] == second[1][0]


def test_training_transform_ignores_other_validation_points_and_held_out_targets():
    rng = np.random.default_rng(2)
    z, targets = rng.normal(size=(25, 4)), rng.normal(size=(25, 2))
    val = np.arange(5)
    original = study.predict(z, targets, val)
    z[1:5] *= 100
    targets[:5] -= 300
    np.testing.assert_allclose(study.predict(z, targets, val)[:, 0], original[:, 0], atol=1e-12)


def test_refit_matches_registered_test_and_selects_per_endpoint():
    rng = np.random.default_rng(27)
    x, y, z = rng.normal(size=36), rng.normal(size=36), rng.normal(size=(36, 3))
    targets = np.column_stack((x, y))
    for j, penalty in enumerate(study.PENALTIES):
        assert study.refit(z, targets, (j, j)) == pytest.approx(
            _gcm_krr(x, y, z, None, None, ridge=penalty), abs=1e-12)
    assert study.choose(np.array([[1., 4.], [1., 3.], [3., 2.], [4., 1.]])) == (0, 3)
