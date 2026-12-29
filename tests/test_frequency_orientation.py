"""Exercise conflict handling, CPDAG equivalence and paired denominators."""
from graphlib import CycleError, TopologicalSorter
from itertools import combinations, product

import numpy as np
import pytest

from extension import frequency_orientation as study


def test_every_four_node_markov_class_matches_the_intersection_of_dags():
    # Determine compelled edges by enumerating DAGs with each skeleton and collider set.
    pairs = list(combinations(range(4), 2))
    classes = {}
    for marks in product((0, 1, -1), repeat=len(pairs)):
        arcs = {pair if m == 1 else pair[::-1] for pair, m in zip(pairs, marks) if m}
        parents = {i: {a for a, b in arcs if b == i} for i in range(4)}
        try:
            TopologicalSorter(parents).prepare()
        except CycleError:
            continue
        skeleton = frozenset(pair for pair, m in zip(pairs, marks) if m)
        colliders = frozenset((a, i, b) for i, incoming in parents.items()
                              for a, b in combinations(sorted(incoming), 2) if (a, b) not in skeleton)
        classes.setdefault((skeleton, colliders), arcs.copy()).intersection_update(arcs)
    assert len(classes) == 185
    for (skeleton, colliders), compelled in classes.items():
        observed = study.orient(skeleton, colliders)
        assert observed.valid and observed.arrows == compelled


def test_conflicts_are_symmetric_and_do_not_trigger_propagation():
    chain = {(0, 1), (1, 2), (2, 3), (1, 4)}
    pattern = study.orient(chain, {(0, 1, 2), (1, 2, 3)})
    assert not pattern.valid and pattern.conflicts == {(1, 2)}
    assert pattern.arrows == {(0, 1), (3, 2), (1, 4)}
    assert "collider_conflict" in pattern.issues
    # Two R1 requests in the same round must not be settled by node order.
    skeleton = {(0, 1), (1, 2), (2, 3), (1, 4), (2, 5)}
    p = study.orient(skeleton, {(0, 1, 4), (3, 2, 5)})
    assert "meek_conflict" in p.issues and p.conflicts == {(1, 2)}
    assert not p.valid


def test_missing_extension_and_unrequested_colliders_are_invalid():
    cycle = {(0, 1), (1, 2), (2, 3), (0, 3)}
    assert "no_extension" in study.orient(cycle, set()).issues
    star = {(0, 1), (0, 2), (0, 3)}
    extra = study.orient(star, {(1, 0, 2), (1, 0, 3)})
    assert "extra_collider" in extra.issues and not extra.valid
    assert not study.extendible({(0, 1), (0, 2), (1, 2)}, {(0, 1), (1, 2), (2, 0)}, set())


def test_one_edit_per_pair_and_no_cpdag_score_for_invalid_outputs():
    truth = study.orient({(0, 1), (1, 2), (2, 3)}, {(0, 1, 2)})
    other = study.orient(truth.skeleton, {(1, 2, 3)})
    score = study.distance(other, truth)
    assert score["cpdag_shd"] == 3 and score["reversed"] == 1 and score["skeleton_shd"] == 0
    assert score["lower"] == score["upper"] == score["mark_shd"] == 3
    wrong = study.orient(truth.skeleton | {(3, 4)}, {(0, 1, 2), (1, 2, 3)})
    score = study.distance(wrong, truth)
    assert score["cpdag_shd"] is None
    assert score["lower"] == 1 < score["mark_shd"] <= score["upper"] == 4
    with pytest.raises(ValueError, match="invalid target"):
        study.distance(truth, wrong)


def test_paired_differences_keep_all_graphs_and_handle_empty_resamples():
    def trial(valid, shd, lower, upper):
        return dict(invalid=int(not valid), cpdag_shd=shd if valid else None, mark_shd=shd,
                    skeleton_shd=1, lower=lower, upper=upper)

    certain, other, uncertain = trial(True, 2, 2, 2), trial(True, 3, 3, 3), trial(False, 4, 1, 5)
    draws = np.array([[0, 0], [1, 1], [1, 0]])
    a, b = [certain, uncertain], [other, certain]
    stats = study.pair(a, b, draws)
    assert stats["both_valid"] == 1 and stats["cpdag_shd"] == -1
    assert stats["empty_draws"] == 1 and stats["cpdag_shd_lo"] is stats["cpdag_shd_hi"] is None
    assert stats["mark_shd"] == .5 and stats["lower"] == -1 and stats["upper"] == 1
    empty = study.pair(a, [uncertain, other], draws)
    assert empty["both_valid"] == 0 and empty["cpdag_shd"] is None and empty["empty_draws"] == 3
    assert empty["mark_shd"] == -.5


def test_archive_must_match_the_published_digest_before_replay(tmp_path):
    (tmp_path / "frequency-v2.9.0.tar.gz").write_bytes(b"incorrect")
    with pytest.raises(ValueError, match="wrong archive"):
        study.load(tmp_path)
