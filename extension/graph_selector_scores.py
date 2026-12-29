"""Reselect a test on training graphs and compare adjacency F1 on evaluation graphs."""
from numbers import Integral

import numpy as np

from extension import graph_queries_summary as queries
from extension.graph_selector import OMEGAS, ng, settings
from extension.graph_settings_scores import SEARCH_METHODS as METHODS
from extension.summarize_networks import require


METRICS = ("null_rate", "edge_recall", "balanced")
COUNTS = tuple(c+s for c in ("null", "edge") for s in ("", "_completed", "_rejected"))
STABILITY = .80


def index(rows):
    tasks = list(ng.layers.schedule(ng.PLAN))
    require(len(METHODS) == len(set(METHODS)) == 10 and "fisher_z" not in METHODS
            and OMEGAS == (.4, 1.6) and queries.ALPHA == .05, "changed selection design")
    records, sizes = {}, {}
    for r in rows:
        g, w, m = key = r["graph_id"], r["omega"], r["method"]
        require(g in range(len(tasks)) and w in OMEGAS and m in METHODS and key not in records
                and all(r[k] == tasks[g][k] for k in ("density", "split", "rep")), "unmatched graph")
        f1 = r["adj_f1"]
        require((f1 is None if r["split"] == "training" else f1 is not None and 0 <= f1 <= 1),
                "wrong adjacency score or split")
        require(all(isinstance(r[k], Integral) for k in COUNTS), "noninteger count")
        for c in ("null", "edge"):
            require(0 <= r[c+"_rejected"] <= r[c+"_completed"] <= r[c] and r[c] > 0
                    and sizes.setdefault((g, c), r[c]) == r[c], "unmatched question counts")
        records[key] = dict(r, **queries.score(r))
    require(len(records) == 1440, "incomplete selection data")
    return tasks, records


def choose(training, f1, train_ids, test_ids):
    """Use manifest order for ties. Repeat both selection and the evaluation maximum."""
    chosen = training.mean(axis=1).argmax()
    picks = training[:, train_ids].mean(axis=2).argmax(axis=0)
    means = f1.mean(axis=1)
    scores = f1[:, test_ids].mean(axis=2)
    selected = scores[picks, np.arange(len(picks))]
    gap = means.max()-means[chosen]
    frequency = np.mean(picks == chosen)
    # Allow arithmetic roundoff at an exact .01 difference of two means.
    within = gap <= queries.PLAN["shortfall_margin"] + 8*np.finfo(float).eps
    result = dict(chosen=METHODS[chosen], pick_probability=frequency,
                  best_observed=METHODS[means.argmax()], best_mean=means.max(),
                  **queries.interval("selected_f1", means[chosen], selected),
                  **queries.interval("shortfall", gap, scores.max(axis=0)-selected),
                  within_margin=bool(within), stable=bool(frequency >= STABILITY))
    rivals = [dict(method=m, pick_probability=np.mean(picks == j),
                   **queries.interval("adj_f1", means[j], scores[j]),
                   **queries.interval("difference", means[chosen]-means[j], selected-scores[j]))
              for j, m in enumerate(METHODS)]
    return result, rivals


def interval(name, vector, draws):
    """Retain equal graph weights. A missing graph rate makes its mean undefined."""
    if not np.isfinite(vector).all():
        return {name+s: None for s in ("", "_lo", "_hi")}
    return queries.interval(name, vector.mean(), vector[draws].mean(axis=1))


def analyze(rows):
    tasks, records = index(rows)
    data, draws = {}, {}
    for stream, split in enumerate(("training", "evaluation"), 1):
        ids = [g for g, task in enumerate(tasks) if task["split"] == split]
        n = ng.PLAN[split+"_per_density"]
        require([tasks[g]["density"] for g in ids] == [d for d in ng.PLAN["density"] for _ in range(n)],
                "wrong density order")
        draws[split] = queries.bootstrap.resamples(n, stream)
        require(draws[split].shape == (4000, len(ids)), "changed resampling schedule")
        for w in OMEGAS:
            groups = [[records[g, w, m] for g in ids] for m in METHODS]
            fields = METRICS + COUNTS + (("adj_f1",) if split == "evaluation" else ())
            data[w, split] = {k: np.array([[r[k] for r in group] for group in groups],
                                          int if k in COUNTS else float) for k in fields}

    selection, candidates, contrasts, transfer = [], [], [], []
    a, b = draws["training"], draws["evaluation"]
    for w, other in zip(OMEGAS, reversed(OMEGAS)):
        evaluation = data[w, "evaluation"]
        primary, rivals = choose(data[w, "training"]["balanced"], evaluation["adj_f1"], a, b)
        sensitivity, _ = choose(data[other, "training"]["balanced"], evaluation["adj_f1"], a, b)
        selection.append(dict(omega=w, **primary))
        transfer.append(dict(training_omega=other, evaluation_omega=w, **sensitivity))
        for j, rival in enumerate(rivals):
            row = dict(omega=w, **rival)
            for split, ids in draws.items():
                values = data[w, split]
                for k in METRICS:
                    row.update(interval(split+"_"+k, values[k][j], ids))
                for k in COUNTS:
                    row[split+"_"+k] = int(values[k][j].sum())
            candidates.append(row)
        for left, right in settings.PAIRS:
            row = dict(omega=w, left=left, right=right)
            for k in (*METRICS, "adj_f1"):
                x, y = evaluation[k][METHODS.index(left)], evaluation[k][METHODS.index(right)]
                row.update(interval(k, x-y, b))
            contrasts.append(row)
    return dict(selection=selection, candidates=candidates, contrasts=contrasts, transfer=transfer)
