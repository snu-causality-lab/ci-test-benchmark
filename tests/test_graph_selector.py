"""Match the missing cells to the original fixed graph bank."""
from collections import Counter

from extension import graph_selector as study
from extension.graph_settings_scores import SEARCH_METHODS


def test_missing_selection_tasks():
    tasks = study.schedule()
    assert len(tasks) == 144
    assert all(set(study.order(t)) == set(SEARCH_METHODS) - {"gcm_krr", "kci_causal_learn"} for t in tasks)
    assert SEARCH_METHODS == (study.prior.KCI, "gcm_cv", "kci_causal_learn", "gcm_krr", *study.settings.CONFIGS)
    for split in ("training", "evaluation"):
        groups = Counter(t["graph_id"] for t in tasks if t["split"] == split)
        assert set(groups.values()) == {2}
        task = next(t for t in tasks if t["split"] == split)
        arcs, _ = study.base.population(task)
        pairs = {tuple(sorted((a, b))) for a, b, _ in arcs}
        queries = list(study.questions(task, arcs))
        assert {(a, b) for (a, b, _, _), null in queries if not null} == pairs
        assert any(null for _, null in queries) == (split == "training")
        assert all(1 <= len(q[2]) <= 3 for q, _ in queries)
