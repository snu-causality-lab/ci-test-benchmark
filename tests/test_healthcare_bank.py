"""Selection and query scoring checks independent of the HEALTHCARE measurements."""

import gzip

import pytest

from extension import healthcare_summary as hs


def test_unequal_classes_exact_cutoff_and_failed_calls():
    # Two of the three alternatives reject. The failed one remains in the denominator.
    assert hs.balanced([True, False, False, False], [.06, .05, .01, None], .05) == pytest.approx(5/6)
    assert hs.balanced([True, False], [None, .05], .05) == .5
    assert hs.balanced([True, False], [.05, .06], .05) == 0.
    with pytest.raises(ValueError):
        hs.balanced([False], [.2], .05)
    with pytest.raises(ValueError):
        hs.balanced([True, False], [.6], .05)


def test_response_validation_and_overlap():
    assert hs.response("ok", "0.2") == .2
    assert hs.response("worker_exit", "") is None
    for status, p in [("ok", "nan"), ("ok", "1.5"), ("error", ".2"), ("", "")]:
        with pytest.raises(ValueError):
            hs.response(status, p)


def test_compact_bank_excludes_weak_witness_only_in_sensitivity():
    spec = dict(case="toy", panel="mixed", oracle_queries=3)
    plan = dict(panels={"mixed": ["a"]}, alpha=.05, n=[100])
    archived = {("toy", 100, "a"): [dict(balanced=.75, adj_f1=.8, search_success=1)]}
    bank = [dict(is_null=1, retained=1, original=1), dict(is_null=0, retained=1, original=0),
            dict(is_null=0, retained=0, original=0)]
    text = ",".join(hs.COLUMNS) + "\n" + (
        "100,a,0,0,1,ok,.7,ok,.01,1.2,1.1,77,0\n"
        "100,a,0,1,0,ok,.04,,,,,,\n"
        "100,a,0,2,0,error,,,,,,,\n")
    groups, costs = hs.read_answers(spec, plan, archived, bank, gzip.compress(text.encode()))
    draw = groups[100, "a"][0]
    assert draw["oracle_fixed"] == .75 and draw["witnessed_fixed"] == 1.
    assert draw["adj_f1"] == .8 and costs[0]["completed"] == 2
    assert costs[0]["overlap_decision_changes"] == 1
    corrupt = text.replace("100,a,0,1,0", "100,a,0,1,1")
    with pytest.raises(ValueError, match="label"):
        hs.read_answers(spec, plan, archived, bank, gzip.compress(corrupt.encode()))


def test_heldout_search_scores_stay_fixed_under_bank_replacement():
    plan = dict(cases=[{"id": "toy"}], panels={"mixed": ["gfcm_author", "b"]},
                seed=30, n=[100], replicates=4, bootstrap=20)
    spec = dict(case="toy", panel="mixed")
    groups = {}
    for j, method in enumerate(plan["panels"]["mixed"]):
        groups[100, method] = [
            dict(oracle_fixed=float(rep % 2 == j), local_fixed=float(rep % 2 != j),
                 adj_f1=float(j == rep % 2), search_success=True)
            for rep in range(4)]
    result = hs.analyze(spec, plan, groups)
    choices = {(r["split"], r["rule"]): r for r in result["choices"]}
    assert choices["even_to_odd", "oracle_fixed"]["methods"] == "gfcm_author"
    assert choices["odd_to_even", "oracle_fixed"]["methods"] == "b"
    for split in ("even_to_odd", "odd_to_even"):
        assert choices[split, "oracle_fixed"]["adj_f1"] == 0.
        assert choices[split, "local_fixed"]["adj_f1"] == 1.
    for group in groups.values():
        for row in group:
            row["oracle_fixed"] = .5
    for row in hs.analyze(spec, plan, groups)["choices"]:
        if row["rule"] == "oracle_fixed":
            assert row["methods"] == "gfcm_author|b" and row["adj_f1"] == .5
