import numpy as np
import pytest

from extension import frequency as runner, frequency_summary as summary


def test_frequency_design_and_independent_generator():
    jobs = runner.schedule()
    assert len(jobs) == 864
    cells = [(t["graph_id"], t["method"], t["omega"], a) for t in jobs for a in t["thresholds"]]
    assert len(set(cells)) == len(cells) == 2592
    assert len(summary.references()) == 432
    for gid in (0, 23, 49, 71):
        base = next(t for t in jobs if t["graph_id"] == gid)
        hashes = set()
        for omega in runner.GRID["omega"]:
            task = dict(base, omega=omega)
            arcs, y = runner.population(task)
            expected, checksum = summary.regenerate(task)
            assert expected == list(map(list, arcs))
            assert checksum == runner.ng.data_digest(y)
            hashes.add(checksum)
            if omega == 1.6:
                np.testing.assert_array_equal(y, runner.ng.population(task)[1])
        assert len(hashes) == 3


def test_reject_non_numeric_metadata_and_extra_fields():
    row = dict(alpha=.2, trace=[], rss_mib=80., cpu_s=.1, wall_s=.2, warning_count=0, status="QueryLimit")
    summary.validate_search(row)
    for change in (dict(wall_s=-1.), dict(trace=["bad"]), dict(error="ValueError"), dict(cpu_s=np.nan),
                   dict(status="unknown"), dict(extra=7)):
        with pytest.raises(ValueError):
            summary.validate_search(dict(row, **change))


def test_threshold_changes_the_queries():
    # The earlier deletion would pass at .30 but the search now stops at a new neighbor.
    previous = dict(alpha=.10, status="ok", edges=[[0, 3]], trace=[[0, 1, [3], .22]])
    after = dict(alpha=.30, status="ok", edges=[[0, 3], [1, 2]],
                 separators=[[0, 1, [2]]], trace=[[0, 1, [2], .7]])
    (_, counts), = summary.follow([previous, after], {(0, 1), (0, 3)})
    assert counts["removed"] == counts["below_or_equal"] == counts["new_fp"] == 1
    assert counts["repeated"] == counts["retained"] == counts["survived_first"] == 0


def test_published_frequency_plot():
    from xml.etree import ElementTree
    from extension.plot_frequency import render

    folder = runner.ROOT/"results/frequency"
    fig = render(folder/"contrasts.csv")
    assert (folder/"adjacency.svg").read_text() == fig
    assert len(list(ElementTree.fromstring(fig).iter("{http://www.w3.org/2000/svg}circle"))) == 21
