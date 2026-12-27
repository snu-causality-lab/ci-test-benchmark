"""Example adapter. Rank-transform continuous marginals and test partial correlation."""

import numpy as np
from scipy.special import ndtri
from scipy.stats import rankdata

from ci_benchmark.methods import run


def test(x, y, z, *, rng, column_types):
    if set(column_types) != {"continuous"}:
        raise ValueError("Normal scores in this example require continuous columns")
    ranks = rankdata(np.column_stack((x, y, z)), method="average", axis=0)
    transformed = ndtri((ranks - .5) / len(x))
    return run("fisher_z", transformed[:, 0], transformed[:, 1], transformed[:, 2:], rng)
