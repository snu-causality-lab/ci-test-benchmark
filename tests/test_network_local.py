"""Tiny labeled examples for retrospective within-network selection."""

import gzip

import pytest

from extension import network_local as local


def toy():
    methods = ["gfcm_author", "ffci_tetrad"]
    plan = dict(seed=9, bootstrap=30, replicates=4, n=[100], panels={"mixed": methods},
                cases=[dict(id=k, panel="mixed") for k in "abc"])
    groups = {}
    for name, n, method in local.grid(plan):
        rows = []
        for rep in range(4):
            # For a, the training winner is the default and the evaluation winner is FFCI.
            winner = (name == "a") != bool(rep % 2)
            correct = int(winner == (method == methods[0]))
            rows.append(dict(rep=rep, counts=(1, 1, 1 - correct, 1, 1, correct),
                             balanced=float(correct), search_success=True, adj_f1=float(correct)))
        groups[name, n, method] = rows
    return plan, groups


def select(rows, **fields):
    row, = [r for r in rows if all(r[k] == v for k, v in fields.items())]
    return row


def test_holdout_and_omission_do_not_change_selection():
    plan, groups = toy()
    result = local.analyze(plan, groups)
    split = "even_to_odd"
    for rule, method in (("local_fixed", "gfcm_author"), ("fixed", "ffci_tetrad")):
        row = select(result["choices"], split=split, case="a", rule=rule)
        assert row["methods"] == method
        assert row["adj_f1"] == (rule == "fixed")
    reverse = select(result["choices"], split="odd_to_even", case="a", rule="local_fixed")
    assert reverse["methods"] == "ffci_tetrad" and reverse["adj_f1"] == 0
    # Omitting a as a target must leave it as a training peer of b and c.
    for name in "bc":
        row = select(result["choices"], split=split, case=name, rule="fixed")
        assert row["methods"] == "gfcm_author|ffci_tetrad"
    row = select(result["overview"], split=split, scope="omit", case="a",
                 contrast="fixed_minus_typed_default")
    assert row["cells"] == row["lower"] == 2 and row["adj_f1"] == -.5
    assert row["adj_f1_reselect_lo"] == row["adj_f1_reselect_hi"] == -.5


def test_reselection_varies_with_training_even_on_constant_evaluation():
    plan, groups = toy()
    for name, n, method in local.grid(plan):
        if name == "a":
            r = groups[name, n, method][2]
            r["balanced"] = 1. - r["balanced"]
    row = select(local.analyze(plan, groups)["contrasts"], split="even_to_odd", case="a",
                 contrast="local_fixed_minus_typed_default")
    assert row["adj_f1_lo"] == row["adj_f1_hi"] == .5
    assert row["adj_f1_reselect_lo"] < .5 < row["adj_f1_reselect_hi"]


def test_compact_replay_checks_denominators_failures_and_order():
    plan, groups = toy()
    row = groups["a", 100, "gfcm_author"][0]
    row.update(counts=(4, 2, 1, 2, 1, 1), balanced=.375, search_success=False, adj_f1=0.)
    blob = local.pack(plan, groups)
    replay = local.unpack(plan, blob)
    assert local.analyze(plan, replay) == local.analyze(plan, groups)
    assert blob == local.pack(plan, groups)
    row["balanced"] = .75
    with pytest.raises(ValueError, match="balanced"):
        local.unpack(plan, local.pack(plan, groups))
    row.update(balanced=.375, adj_f1=1.)
    with pytest.raises(ValueError, match="search"):
        local.unpack(plan, local.pack(plan, groups))
    lines = gzip.decompress(blob).splitlines(keepends=True)
    lines[1], lines[2] = lines[2], lines[1]
    with pytest.raises(ValueError, match="schedule"):
        local.unpack(plan, gzip.compress(b"".join(lines)))
