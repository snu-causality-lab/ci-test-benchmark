import numpy as np
import pytest

from ci_benchmark.kernel_extensions import run_blitz, run_fastkci


@pytest.fixture
def example():
    rng = np.random.default_rng(4831)
    x, y, z1, z2 = rng.normal(size=(4, 48))
    return x, y, np.column_stack((z1, z2))


def test_fastkci_rejects_conditioning_without_an_eligible_block(example):
    x, y, z = example
    with pytest.raises(ValueError, match="six rows"):
        run_fastkci(x[:5], y[:5], z[:5], np.random.default_rng(4))


@pytest.mark.parametrize("dz", [0, 2])
def test_fastkci_repeats_and_restores_legacy_rng(example, dz):
    pytest.importorskip("causallearn")
    x, y, z = example
    state = np.random.get_state()
    pvalue = run_fastkci(x, y, z[:, :dz], np.random.default_rng(29))
    assert 0.0 <= pvalue <= 1.0
    assert pvalue == run_fastkci(x, y, z[:, :dz], np.random.default_rng(29))
    afterwards = np.random.get_state()
    np.testing.assert_array_equal(state[1], afterwards[1])
    assert state[0] == afterwards[0] and state[2:] == afterwards[2:]


@pytest.mark.parametrize("dz", [0, 2])
def test_blitz_repeats_with_the_pinned_author_package(example, dz):
    packages = pytest.importorskip("rpy2.robjects.packages")
    if not packages.isinstalled("BLITZ"):
        pytest.skip("pinned author BLITZ package is optional")
    x, y, z = example
    pvalue = run_blitz(x, y, z[:, :dz], np.random.default_rng(29))
    assert 0.0 <= pvalue <= 1.0
    assert pvalue == run_blitz(x, y, z[:, :dz], np.random.default_rng(29))
