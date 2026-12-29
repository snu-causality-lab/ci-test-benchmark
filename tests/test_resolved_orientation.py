"""Check the fixed sink rule without calling a CI procedure."""
from graphlib import TopologicalSorter
from itertools import combinations, product

import numpy as np
import pytest

from extension import resolved_orientation as study


def test_opposite_declarations_depend_on_the_observed_tie_order():
    skeleton = {(0, 1), (1, 2), (2, 3)}
    requested = {(0, 1, 2), (1, 2, 3)}
    a, b = [study.resolve(4, skeleton, requested, t) for t in study.PRIORITIES]
    assert a.order[0] == 0 and b.order[0] == 3
    assert a.colliders == {(1, 2, 3)} and b.colliders == {(0, 1, 2)}
    assert a.cost == b.cost == 1
    assert a.pattern.skeleton == b.pattern.skeleton == skeleton
    assert a.pattern.valid and b.pattern.valid and a.pattern.arrows != b.pattern.arrows
    with pytest.raises(ValueError, match="priority"):
        study.resolve(4, skeleton, requested, "truth")
    with pytest.raises(ValueError, match="triple"):
        study.resolve(4, skeleton, {(0, 1, 3)}, "smallest")


def test_an_unavoidable_new_collider_costs_one_and_does_not_change_skeleton():
    cycle = {(0, 1), (1, 2), (2, 3), (0, 3)}
    a = study.resolve(5, cycle, set(), "smallest")
    assert a.order[:2] == (4, 0)  # Isolated node costs zero.
    assert a.pattern.valid and a.pattern.skeleton == cycle
    assert a.cost == 1 and a.colliders == {(1, 0, 3)}
    TopologicalSorter({b: {i for i, j in a.arcs if j == b} for b in range(5)}).prepare()


def test_feasible_patterns_preserve_the_cpdag_in_both_orders():
    for skeleton, requested in [
        (set(), set()),
        ({(0, 1), (1, 2), (2, 3)}, {(0, 1, 2)}),
        ({(0, 1), (0, 2), (1, 2), (1, 3), (2, 3)}, {(0, 1, 3), (0, 2, 3)}),
    ]:
        original = study.strict.orient(skeleton, requested)
        assert original.valid
        for t in study.PRIORITIES:
            answer = study.resolve(4, skeleton, requested, t)
            assert answer.pattern == original and answer.cost == 0
            assert answer.colliders == requested


def test_local_cost_minimization_for_every_decision_vector_on_a_star():
    # Check each next sink by evaluating the collider outcomes directly.
    skeleton = {(0, i) for i in range(1, 5)}
    triples = [(i, 0, j) for i, j in combinations(range(1, 5), 2)]
    for flags in product((0, 1), repeat=len(triples)):
        requested = {q for q, v in zip(triples, flags) if v}
        for priority in study.PRIORITIES:
            answer = study.resolve(5, skeleton, requested, priority)
            remaining = set(range(5))
            for sink in answer.order:
                active = [q for q in triples if set(q) <= remaining]
                charge = {v: sum((q[1] == v) != (q in requested) for q in active if v in q)
                          for v in remaining}
                tie = min if priority == "smallest" else max
                assert sink == tie(i for i, c in charge.items() if c == min(charge.values()))
                remaining.remove(sink)
            assert not remaining and answer.cost == len(answer.colliders ^ requested)


def test_pooled_precision_and_missing_bootstrap_denominator():
    draws = np.array([[0, 0], [0, 1], [1, 1]])
    first = [dict(tp=1, count=1), dict(tp=0, count=4)]
    second = [dict(tp=2, count=2), dict(tp=0, count=0)]
    point, values = study.precision(first, "tp", "count", draws)
    assert point == .2
    np.testing.assert_array_equal(values, [1., .2, 0.])
    assert study.precision(second, "tp", "count", draws) == (1., None)
    assert study.precision(second[1:], "tp", "count", None) == (None, None)


def test_input_digest_checked_before_reading_records(tmp_path):
    (tmp_path/"frequency-v2.9.0.tar.gz").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="wrong archive"):
        study.load(tmp_path)
