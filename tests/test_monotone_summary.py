"""Graph-level reselection, class weights and independent SEM replay."""
import numpy as np
import pytest

from extension import monotone_summary as report
from extension.monotone_graph import METHODS, SUBSET, schedule


def test_reselection_and_restricted_comparison():
    train = np.zeros((10, 2))
    train[0] = 1.
    train[2], train[4] = [.9, .1], [.1, .9]
    test = np.zeros_like(train)
    test[2], test[4], test[5] = [.1, .2], [.4, .8], [.7, .4]
    draw = np.array([[0, 0], [1, 1]])
    full = report.select(METHODS, train, test, draw, draw)
    assert full == report.scores.choose(train, test, draw, draw)
    assert full[0]["chosen"] == METHODS[0]
    outcome, rivals = report.select(SUBSET, train, test, draw, draw)
    assert outcome["chosen"] == SUBSET[0] and outcome["best_observed"] == SUBSET[1]
    assert outcome["pick_probability"] == .5 and not outcome["stable"]
    assert outcome["shortfall_lo"] == pytest.approx(.015)
    assert outcome["shortfall_hi"] == pytest.approx(.585)
    assert [r["method"] for r in rivals] == list(SUBSET)


def test_count_errors_without_excluding_a_graph():
    c = dict.fromkeys(report.scores.COUNTS, 0)
    for null, p in [(True, None), (True, .7), (False, .05), (False, None)]:
        report.original.tally(c, dict(null=null, p=p, status="ok" if p is not None else "ValueError"))
    result = report.queries.score(c)
    assert result == dict(null_rate=0., edge_recall=1., balanced=.5)


def test_verify_sem_and_detect_changed_sample(monkeypatch):
    task = schedule()[0]
    arcs, sample = report.study.population(task)
    assert report.regenerate(task)[0] == list(map(list, arcs))
    sample[0, 0] += .01
    monkeypatch.setattr(report.study, "population", lambda _: (arcs, sample))
    with pytest.raises(ValueError, match="innovations"):
        report.regenerate(task)


def test_duplicate_or_misplaced_graph_rejected():
    row = dict(schedule()[0], method=METHODS[0])
    for training, held in (([row, row], []), ([], [row])):
        with pytest.raises(ValueError, match="graph"):
            report.analyze(training, held)


def test_replay_checks_marginal_answers_across_methods():
    from collections import Counter
    from itertools import combinations

    meta = dict(schedule()[13], method=METHODS[0])
    assert meta["split"] == "evaluation" and meta["rep"] != 0
    pairs = list(combinations(range(20), 2))
    trace = [[i, j, [], .8] for i, j in pairs]
    search = dict(status="ok", trace=trace, alpha=.05, cpu_s=.1, wall_s=.2, rss_mib=50., warning_count=0,
                  edges=[], separators=[[i, j, []] for i, j in pairs], colliders=[], queries_by_order=[190, 0, 0, 0])
    args = search, [[0, 1, .6]], np.zeros((256, 20)), {}, Counter(), Counter()
    row = report.evaluation_row(meta, *args)
    assert row["adj_f1"] == 0 and row["queries"] == 190
    trace[0][-1] = .7
    with pytest.raises(ValueError, match="HSIC"):
        report.evaluation_row(dict(meta, method=METHODS[1]), *args)
