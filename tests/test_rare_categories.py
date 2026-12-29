import numpy as np

from extension import rare_categories as study


def test_common_innovations_and_strata():
    assert len(set(study.schedule())) == 48
    for split in study.COUNTS:
        a, b = [study.draw(d, split, 4) for d in ("balanced", "rare")]
        assert np.array_equal(a[2][:, 0], b[2][:, 0])
        assert np.all(a[2][:, 1] >= b[2][:, 1])
        def noise(sample):
            mu, sd = study.dgp._normal_x(sample[2])
            return (sample[0]-mu)/sd
        np.testing.assert_allclose(noise(a), noise(b), rtol=0, atol=2e-15)


def test_independent_reconstruction():
    from extension.rare_categories_summary import reconstruct
    for split in study.COUNTS:
        for design in ("balanced", "rare"):
            for rep in (0, 7, 51):
                assert study.data_digest(*study.draw(design, split, rep)) == study.data_digest(
                    *reconstruct(design, split, rep))
