import os

import numpy as np
import pytest

from ci_benchmark import runner
from ci_benchmark.ffci_adapter import _backend as tetrad_backend
from ci_benchmark.methods import run


def test_declared_generator_types():
    for family in ("mixed", "continuous_binary"):
        spec = {"family": family, "dz": 3}
        assert runner.binary_columns(spec, False) == (False, True, False, True, False)
        assert runner.binary_columns(spec, True) == (True, False, False, True, False)
    assert runner.binary_columns({"family": "binary_dispersion", "dz": 2}, False) == (
        True, False, False, False,
    )
    assert runner.binary_columns({"family": "categorical", "dz": 1}, False) == (True,) * 3
    assert runner.binary_columns({"family": "gaussian_copula", "dz": 2}, False) is None


def test_typed_query_rejects_invalid_binary_data():
    x = np.arange(10, dtype=float)
    with pytest.raises(ValueError, match="only zero or one"):
        run("gfcm_author", x, x, np.empty((10, 0)), np.random.default_rng(1), binary=[True, False])


@pytest.fixture
def typed_fixture():
    rng = np.random.default_rng(108)
    z = rng.normal(size=(48, 2))
    z[:, 1] = z[:, 1] > 0
    x = z[:, 0] + rng.normal(size=48)
    y = (z[:, 0] + rng.normal(size=48)) > 0
    return x, y.astype(float), z


def test_gfcm_matches_author_typed_query(typed_fixture):
    if not os.environ.get("CI_BENCHMARK_FFCI_JAR"):
        pytest.skip("install the pinned optional comparison environment")
    from gfcm import GFCMConfig, unified_test

    x, y, z = typed_fixture
    expected = unified_test(
        x, y, z, config=GFCMConfig(), seed=int(np.random.default_rng(29).integers(2**32)),
        x_cat=False, y_cat=True, z_cat=[False, True],
    )
    got = run("gfcm_author", x, y, z, np.random.default_rng(29), binary=[False, True, False, True])
    assert 0 <= got <= 1
    assert got == expected


def test_ffci_matches_native_boxed_mixed_query(typed_fixture):
    if not os.environ.get("CI_BENCHMARK_FFCI_JAR"):
        pytest.skip("install the pinned optional comparison environment")
    _, tetrad, java = tetrad_backend()
    x, y, z = typed_fixture
    columns = (x, y, z[:, 0], z[:, 1])
    binary = [False, True, False, True]
    variables = java.util.ArrayList()
    for i, kind in enumerate(binary):
        variable = tetrad.data.DiscreteVariable(f"V{i}", 2) if kind else tetrad.data.ContinuousVariable(f"V{i}")
        variables.add(variable)
    box = tetrad.data.MixedDataBox(variables, len(x))
    for j, (column, kind) in enumerate(zip(columns, binary, strict=True)):
        for i, value in enumerate(column):
            boxed = java.lang.Integer(int(value)) if kind else java.lang.Double(float(value))
            box.set(i, j, boxed)
    native = tetrad.search.test.FfCi(tetrad.data.BoxDataSet(box, variables))
    condition = java.util.HashSet(variables.subList(2, 4))
    expected = native.checkIndependence(variables.get(0), variables.get(1), condition).getPValue()
    got = run("ffci_tetrad", x, y, z, np.random.default_rng(29), binary=binary)
    assert 0 <= got <= 1
    assert got == expected
