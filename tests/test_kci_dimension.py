import numpy as np
import pytest

from ci_benchmark.methods import run
from extension.kci_dimension import PLAN, dataset, schedule
from extension.kci_grid import evaluate, spectral


def test_schedule_streams_and_datasets():
    for mode, count in (("grid", 304), ("gp", 144)):
        tasks = schedule(mode)
        assert len(tasks) == len(set(tasks)) == count
    a, b, z = dataset(0, "dev_null", 2)
    c, d, w = dataset(3, "dev_null", 2)
    np.testing.assert_array_equal((a, b), (c, d))
    np.testing.assert_array_equal(z, w[:, :2])
    for split in ("null", "reference", "local_3", "dev_localized"):
        assert not np.array_equal(a, dataset(0, split, 2)[0])


def test_gamma_matches_previous_setting_and_spectral_add_one():
    g = np.random.default_rng(700)
    x, y = g.normal(size=(2, 40))
    z = g.normal(size=(40, 5))
    p = run("kci_rbf_median", x, y, z, g)
    assert evaluate(PLAN, "base", x, y, z, 81) == pytest.approx(p, abs=1e-12)
    assert spectral(np.eye(3), 1e10, 999, 921) == .001
    assert spectral(np.eye(3), 0, 999, 921) == 1
    assert spectral(np.zeros((3, 3)), 0, 999, 921) == 1
    value = evaluate(PLAN, "median_0.001_spectral", x, y, z, 81)
    assert value == evaluate(PLAN, "median_0.001_spectral", x, y, z, 81)
    assert value * 1000 == pytest.approx(round(value * 1000))


def test_grid_pairs_and_balancing():
    assert PLAN["methods"] == list(PLAN["grid"])
    assert len(PLAN["methods"]) == 40
    for spec, gamma in PLAN["pairs"]:
        assert PLAN["grid"][spec] == dict(PLAN["grid"][gamma], mode="spectral")
    g = np.random.default_rng(11)
    x, y = g.normal(size=(2, 40))
    z = g.normal(size=(40, 1))
    def p(method):
        return evaluate(PLAN, method, x, y, z, 10)
    assert p("base") == p("balanced_0.001_gamma")
    assert p("wide_0.001_gamma") == p("balanced_wide_0.001_gamma")
    assert abs(p("base") - p("broad_0.001_gamma")) > 1e-5
