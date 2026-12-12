"""Conformance checks for the table and factor inputs to the R tests."""

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from ci_benchmark import r_extensions as adapters
from ci_benchmark import methods


def test_categorical_table_retains_joint_strata_and_empty_conditioning():
    x = np.array([10, 20, 20, 10, 10, 20])
    y = np.array([1, 1, 2, 2, 3, 3])
    z = np.array([[0, 1], [1, 0], [0, 1], [1, 0], [1, 1], [1, 0]])
    counts = adapters._categorical_table(x, y, z)
    assert counts.shape == (2, 3, 3)
    np.testing.assert_array_equal(counts[:, :, 0], [[1, 0, 0], [0, 1, 0]])
    np.testing.assert_array_equal(counts[:, :, 1], [[0, 1, 0], [1, 0, 1]])
    np.testing.assert_array_equal(counts[:, :, 2], [[0, 0, 1], [0, 0, 0]])
    np.testing.assert_array_equal(
        adapters._categorical_table(x, y, z[:, :0])[:, :, 0], counts.sum(axis=2)
    )


def test_wuci_dispatch_preserves_large_integer_category_codes(monkeypatch):
    def test_method(x, y, z, _rng, _truth):
        table = adapters._categorical_table(x, y, z)
        assert table.shape == (2, 2, 2)
        np.testing.assert_array_equal(table, [[[1, 0], [0, 1]], [[1, 0], [0, 1]]])
        return 1.0

    monkeypatch.setitem(methods._EXECUTE, "wuci_author", test_method)
    codes = 2**53 + np.array([0, 0, 1, 1], dtype=np.int64)
    z = codes[[0, 2, 0, 2], None]
    pvalue = methods.run("wuci_author", codes, z[:, 0], z, np.random.default_rng(12))
    assert pvalue == 1.0


def test_wuci_requires_pinned_author_revision(monkeypatch):
    export = object()
    r = {
        "requireNamespace": lambda package, quietly: [True],
        "as.character": lambda value: value,
        "packageVersion": lambda package: ["0.1.0"],
        "packageDescription": lambda package, fields: ["unverified-revision"],
        "getExportedValue": lambda package, symbol: export,
    }
    ro = SimpleNamespace(r=r)
    monkeypatch.setitem(sys.modules, "rpy2", SimpleNamespace(robjects=ro))
    monkeypatch.setattr(adapters, "WGCM_DEPENDENCIES", {})
    with pytest.raises(ImportError, match="RemoteSha"):
        adapters._r_export("UCI", "UCI")

    r["packageDescription"] = lambda package, fields: [adapters.UCI_COMMIT]
    assert adapters._r_export("UCI", "UCI") == (ro, export)


def test_mixed_types_and_nonfinite_statistic_fail_before_accepting_p():
    x = np.arange(6.0)
    with pytest.raises(ValueError, match="binary"):
        adapters.run_cg_lrt(x, x, np.empty((6, 0)), np.random.default_rng(12))
    with pytest.raises(RuntimeError, match="invalid statistic"):
        adapters._pvalue(np.nan, 1.0, "mixCItest")


@pytest.mark.parametrize(
    ("package", "method"),
    [
        ("cdcsis", adapters.run_cdcsis),
        ("UCI", adapters.run_wuci),
        ("micd", adapters.run_cg_lrt),
    ],
)
def test_pinned_r_adapter_completes_a_seeded_call(package, method):
    rpy2 = pytest.importorskip("rpy2.robjects")
    if not rpy2.r["requireNamespace"](package, quietly=True)[0]:
        pytest.skip(f"R package {package} is unavailable")

    rng = np.random.default_rng(17)
    z = rng.normal(size=(24, 2))
    x = 0.5 * z[:, 0] + rng.normal(size=len(z))
    y = rng.normal(size=len(z))
    if package == "UCI":
        x = rng.integers(0, 2, len(z))
        y = rng.integers(0, 3, len(z))
        z = rng.integers(0, 2, (len(z), 2))
    elif package == "micd":
        y = np.tile([0, 1], 12)
        z[:, 1] = np.repeat([0, 1], 12)

    first = method(x, y, z, np.random.default_rng(19))
    repeated = method(x, y, z, np.random.default_rng(19))
    assert 0 <= first <= 1
    assert repeated == first
