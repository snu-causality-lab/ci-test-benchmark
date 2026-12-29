import numpy as np
import pytest

from extension import graph_penalty as study


def test_curved_shards_pair_the_previous_dags():
    tasks = study.schedule()
    assert [t["graph_id"] for _, t in tasks] == list(range(72))
    assert all(t["model"] == "curved" and t["method"] == "gcm_krr" for _, t in tasks)
    assert sum(t["split"] == "training" for _, t in tasks) == 24
    assert study.GRID == [.001, .0001, .01, .1]
    comparison = study.references()
    assert len(comparison) == 2 * len(tasks)
    curves = [v for (i, m), v in comparison.items() if m == "kci_causal_learn" and v["split"] == "evaluation"]
    assert sum(int(r["retained"]) for r in curves) == 1224


def test_default_replay_requires_order_p_values_and_decisions():
    original = [[0, 1, [], .01], [0, 2, [], .2], [0, 1, [2], .1]]
    study.same_trace(original, original)
    for changed in (original[::-1], original[:-1], original + original[:1],
                    [*original[:-1], [0, 1, [2], .1 + 1e-14]],
                    [*original[:-1], [0, 1, [2], .09]],
                    [*original[:-1], [0, 1, [3], .1]]):
        with pytest.raises(ValueError):
            study.same_trace(original, changed)


def test_penalty_changes_leave_the_marginal_answers_fixed():
    _, task = study.schedule()[0]
    _, data, _ = study.ng.population(task)
    pairs = [(i, j) for i in range(20) for j in range(i + 1, 20)]
    trace = [[i, j, [], .9] for i, j in pairs]
    for penalty in study.GRID:
        search = study.search(data, 0, trace, penalty)
        assert search["status"] == "ok" and not search["edges"] and search["trace"] == trace
    with pytest.raises(ValueError):
        study.search(data, 0, trace[::-1], study.GRID[0])


def test_training_choices_cannot_see_evaluation_graphs():
    train = np.array([[.5, .5], [.2, .8], [.4, .4], [.0, .0]])
    ix = np.array([[0, 0], [1, 1], [0, 1]])
    winner, picks = study.choose(train, ix)
    assert winner == 0 and picks.tolist() == [0, 1, 0]
