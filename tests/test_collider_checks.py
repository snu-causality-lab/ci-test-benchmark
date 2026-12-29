"""Hand-computed checks of collider error attribution and majority voting."""

import csv

import pytest

from extension import collider_checks as check


def test_skeleton_and_separator_errors_are_disjoint_and_exhaustive():
    edges = {(0, 1), (1, 2), (2, 3), (3, 4)}
    truth = {(0, 1, 2), (2, 3, 4)}
    fitted = {(0, 1), (1, 2), (2, 3), (2, 4)}
    calls = {(1, 2, 3), (1, 2, 4)}
    result = check.decompose((edges, truth), fitted, calls, set())
    assert result["fp_skeleton"] == result["fp_orientation"] == 1
    assert result["fn_skeleton"] == result["fn_orientation"] == 1
    assert result["fp"] == result["fn"] == 2
    assert result["tp"] == result["fn_ambiguous"] == 0
    result = check.decompose((edges, truth), fitted, calls, {(0, 1, 2)})
    assert result["fn_skeleton"] == result["fn_ambiguous"] == 1
    assert result["fn_orientation"] == 0


def test_shielding_is_a_skeleton_error():
    v = (0, 1, 2)
    path = {(0, 1), (1, 2)}
    triangle = path | {(0, 2)}
    assert check.decompose((triangle, set()), path, {v}, set())["fp_skeleton"] == 1
    assert check.decompose((path, {v}), triangle, set(), set())["fn_skeleton"] == 1


@pytest.mark.parametrize("first,second,yes,tie", [
    (.9, .05, True, False), (.05, .9, False, False),
    (.9, .9, False, True), (.05, .05, False, True)])
def test_threshold_ties_and_empty_votes(first, second, yes, tie):
    prior = dict(edges=[[0, 1], [1, 2]], alpha=.05, trace=[[0, 2, [], first]])
    row = dict(status="ok", trace=[[0, 2, [], first], [0, 2, [1], second]], extra=1,
               colliders=[[0, 1, 2]] if yes else [], ambiguous=[[0, 1, 2]] if tie else [])
    declared, ambiguous = check.majority(prior, row, 3)
    assert bool(declared) == yes and bool(ambiguous) == tie
    row["trace"][0][-1] += .001
    with pytest.raises(ValueError, match="cached"):
        check.majority(prior, row, 3)


def test_candidates_come_from_one_endpoint_and_shared_queries_run_once():
    edges = {(i, i + 1) for i in range(4)}
    assert [z for i, j, z in check.queries(edges, 3) if (i, j) == (1, 3)] == [
        (), (0,), (2,), (4,), (0, 2), (2, 4)]
    cycle = {(0, 1), (1, 2), (2, 3), (0, 3)}
    assert len(list(check.queries(cycle, 3))) == 8


def test_failure_invalidates_orientation_but_retains_all_requests():
    prior = dict(edges=[[0, 1], [1, 2]], alpha=.05, trace=[])
    row = dict(status="method_error", trace=[[0, 2, [], None], [0, 2, [1], .8]], extra=2,
               colliders=[], ambiguous=[])
    assert check.majority(prior, row, 3) == (None, None)
    with pytest.raises(ValueError):
        check.majority(prior, dict(row, status="ok"), 3)
    with pytest.raises(ValueError):
        check.majority(prior, dict(row, colliders=[[0, 1, 2]]), 3)
    with pytest.raises(ValueError):
        check.majority(prior, dict(row, trace=row["trace"][:1], extra=1), 3)


def test_final_first_differs_from_original_and_majority():
    prior = dict(edges=[[0, 1], [1, 2]], alpha=.05, colliders=[])
    new = dict(status="ok", trace=[[0, 2, [], .9], [0, 2, [1], .6]], extra=1,
               warning_count=0, cpu_s=1., wall_s=2., rss_mib=3.)
    truth = {(0, 1, 2)}
    scores = check.score_fields(prior, new, truth, set(), truth)
    assert scores["final_first_f1"] == 1.
    assert scores["original_f1"] == scores["majority_f1"] == 0.
    assert scores["ambiguous"] == 1 and scores["no_separator"] == 0


def test_optional_table_verifier_replays_both_contrasts(tmp_path):
    checks = {}
    for i, density in enumerate(("sparse", "dense")):
        checks[i, "toy", "test"] = dict(alpha=.05, density=density, status="ok", extra=1,
                                         wall_s=1., true=1, ambiguous=0, no_separator=0, triples=1,
                                         original_tp=0, original_declared=0, original_f1=0.,
                                         final_first_tp=1, final_first_declared=1, final_first_f1=1.,
                                         majority_tp=1, majority_declared=1, majority_f1=1.)
    item = dict(model="toy", method="test", alpha=.05, graphs=2, complete=2, extra=2, median_extra_s=1.,
                ambiguous=0, no_separator=0, triples=2, original_precision="", original_recall=0.,
                original_f1=0., final_first_precision=1., final_first_recall=1., final_first_f1=1.,
                majority_precision=1., majority_recall=1., majority_f1=1., majority_minus_original=1.,
                majority_minus_original_lo=1., majority_minus_original_hi=1., majority_minus_final_first=0.,
                majority_minus_final_first_lo=0., majority_minus_final_first_hi=0.)
    rows = [dict(graph_id=k[0], model=k[1], method=k[2], **r) for k, r in checks.items()]

    def write(name, data):
        with (tmp_path / name).open("w", newline="") as f:
            writer = csv.DictWriter(f, list(data[0]))
            writer.writeheader()
            writer.writerows(data)

    design = dict(seed=99, pairs=2, bootstrap=4)
    write("trials.csv", rows)
    write("scores.csv", [item])
    assert len(check.verify_tables(tmp_path, checks, design)) == 2
    write("scores.csv", [dict(item, majority_minus_original_lo=.5)])
    with pytest.raises(ValueError, match="majority_minus_original_lo"):
        check.verify_tables(tmp_path, checks, design)
