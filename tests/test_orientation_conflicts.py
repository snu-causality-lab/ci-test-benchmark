"""Opposite collider requests on a fixed, exactly recovered skeleton."""
import pytest

from extension import orientation_conflicts as study


def chain(z):
    # The true 0 -> 1 -> 2 <- 3 entails only the collider at 2.
    trace = [[0, 1, [], .01], [0, 2, [], .01 if z else .3], [0, 3, [], .6],
             [1, 2, [], .02], [1, 3, [], .4], [2, 3, [], .01]]
    if z:
        trace.append([0, 2, z, .3])
    return dict(alpha=.05, edges=[[0, 1], [1, 2], [2, 3]], trace=trace,
                separators=[[0, 2, z], [0, 3, []], [1, 3, []]],
                colliders=[[1, 2, 3]] + ([[0, 1, 2]] if 1 not in z else []))


def test_conflict_requires_two_directions_on_one_edge():
    truth = study.truth(4, [(0, 1, 1.), (1, 2, 1.), (3, 2, 1.)])
    for z in ([], [3]):
        row, witness = study.inspect(chain(z), truth)
        assert row["conflicts"] == row["through_1"] == row["correct_triples"] == 1
        assert row["empty"] == int(not z)
        assert row["d_connected"] == 1
        assert {(r["source"], r["center"], r["p"], r["d_separated"]) for r in witness} == {
            (2, 1, .3, False), (1, 2, .4, True)}
    row, witness = study.inspect(chain([1]), truth)
    assert row["conflicts"] == 0 and witness == []


def test_archived_separators_and_requests_must_agree_with_the_trace():
    truth = study.truth(4, [(0, 1, 1.), (1, 2, 1.), (3, 2, 1.)])
    with pytest.raises(ValueError, match="separator"):
        study.inspect(dict(chain([]), separators=[]), truth)
    with pytest.raises(ValueError, match="collider"):
        study.inspect(dict(chain([]), colliders=[]), truth)
