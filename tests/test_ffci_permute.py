"""Design and input checks for the continuous FFCI permutation experiment."""
import numpy as np
import pytest

from extension import ffci_permute as study
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations


def test_schedule_and_independent_column_order():
    assert [r for j in range(100) for r in study.block(j)] == list(range(2000))
    with pytest.raises(ValueError):
        study.block(100)
    for rep in (0, 1, 999, 1999):
        order = np.random.default_rng([2026122919, rep]).permutation(100)
        assert np.array_equal(study.permutation(rep), order)
        for i, case in enumerate(study.PLAN["cases"]):
            x, y, z = observations(study.old.prior.signs.PLAN, case, "null", rep)
            actual, tag = study.old.draw(i, rep, 100)
            assert tag == matrix_digest((x, y, z))
            assert matrix_digest(study.reorder(actual, order)) == matrix_digest((x, y, z[:, order]))
