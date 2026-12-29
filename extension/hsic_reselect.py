"""Compare fixed PC-Stable settings to an HSIC threshold chosen on training DAGs."""
from itertools import product

import numpy as np

from extension import hsic_baseline as baseline
from extension.hsic_lower import HSIC, base, grid
from extension.summarize_networks import require


KEYS = tuple(product(("rcot_25", "rcot_100", "gcm_krr", "kci_causal_learn"), (.05, .1)))


def _scores(values, shape):
    x = np.asarray(values, dtype=float)
    require(x.shape == shape and np.all((x >= 0) & (x <= 1)), "invalid adjacency F1 panel")
    return x


def analyze(train, evaluation, methods, *, positive_only=False):
    """Use sparse then dense graphs in each split and pair methods by column."""
    alphas = grid(HSIC)
    require(len(alphas) == 17 and set(methods) == set(KEYS), "unexpected comparison grid")
    train = _scores(train, (17, 24))
    evaluation = _scores(evaluation, (17, 48))
    if positive_only:
        require(alphas[-1] == 0 and min(alphas[:-1]) > 0, "wrong positive grid")
        alphas, train, evaluation = alphas[:-1], train[:-1], evaluation[:-1]
    fixed = np.stack([_scores(methods[key], (48,)) for key in KEYS])
    td, ed = base.resamples(12, 1), base.resamples(24, 2)
    require(td.shape == (4000, 24) and ed.shape == (4000, 48), "changed resampling schedule")

    # Column zero is the observed split. Break exact ties by original grid order.
    means = baseline.evaluate(train, td)
    picks = means.argmax(axis=0)
    maximizers = means == means.max(axis=0)
    multiplicity = maximizers.sum(axis=0)
    scores = baseline.evaluate(evaluation, ed)
    control = baseline.reselect(scores, picks)
    thresholds = []
    for j, alpha in enumerate(alphas):
        count = int(np.count_nonzero(picks[1:] == j))
        thresholds.append(dict(method=HSIC, alpha=alpha, training_adj_f1=means[j, 0],
                               evaluation_adj_f1=scores[j, 0], selected=int(picks[0] == j),
                               count=count, frequency=count/len(td), numerical_zeros_only=int(alpha == 0.),
                               training_maximizers=int(multiplicity[0]),
                               tied_draws=int(np.count_nonzero(multiplicity[1:] > 1)),
                               maximizer_count=int(np.count_nonzero(maximizers[j, 1:]))))

    contrasts, jobs = [], []
    for j, values in enumerate(baseline.evaluate(fixed, ed)):
        method, alpha = KEYS[j]
        delta = fixed[j] - evaluation[picks[0]]
        row = dict(method=method, alpha=alpha, hsic_alpha=alphas[picks[0]],
                   adj_f1=values[0], hsic_adj_f1=control[0],
                   wins=int(np.count_nonzero(delta > 0)), ties=int(np.count_nonzero(delta == 0)),
                   losses=int(np.count_nonzero(delta < 0)))
        baseline.difference(row, "difference", values-control, jobs)
        contrasts.append(row)
    baseline.bands(jobs)
    return thresholds, contrasts
