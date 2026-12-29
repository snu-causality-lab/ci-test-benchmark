import pytest
import numpy as np

from extension import size_sign as study, size_sign_summary as score


def test_nested_prefix_noise_and_active_columns():
    assert len(study.schedule()) == 150
    for d in (20, 50, 100):
        a, _ = study.draw(0, 5, d)
        b, _ = study.draw(1, 5, d)
        np.testing.assert_allclose(a[1] - b[1], a[2][:, 1], atol=1e-14)
        for i, data in enumerate((a, b)):
            first, _ = study.prior.draws.draw(i, 5, d)
            expected, hashed = score.reconstruct(i, 5, d)
            assert study.data_digest(*first) == hashed
            for x, y, z in zip(first, data, expected):
                assert np.array_equal(x, y[:256]) and np.array_equal(y, z)


def test_nested_trial_integrity():
    samples = {(0, 4): ("all", "prefix")}
    key = ("rcot_100", 4, 0)
    valid = [*key, score.seed("rcot_100", 4), "prefix", "all", .8, "ok", .4, .4, 10., 1, 0]
    pending = {key}
    assert score.check_row(valid, pending, samples)[:4] == (*key, .8)
    with pytest.raises(ValueError):
        score.check_row(valid, pending, samples)
    for index, value in [(3, 0), (4, "all"), (6, 2.), (9, -1.), (12, 2)]:
        changed = valid.copy()
        changed[index] = value
        with pytest.raises(ValueError):
            score.check_row(changed, {key}, samples)
