"""Rebuild coverage from the catalog and released four-setting grid."""
from extension import tuning_coverage as page


def test_tuning_grid():
    cases, grid, counts = page.evidence()
    assert len(cases) == len(set(cases)) == 4
    assert len(grid) == 5
    assert set(counts) == {(method, case, str(setting)) for method, values in grid.items()
                           for case in cases for setting in values}
    assert grid["crt_local_kde"] == [.5, .3, .7, .9]
    assert grid["rcit"] == grid["rcot"] == [100, 25, 50, 200]


def test_coverage_rebuilds():
    text = page.render()
    assert text == page.OUT.read_text()
    assert text.count("](../../docs/ci-tests/") == 26
