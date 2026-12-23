"""Population-checked PC-Stable designs for conditioning orders zero through two."""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, product

import numpy as np

from ci_benchmark.graph import _colliders, _d_separated, _population_query, pc_stable
from ci_benchmark.typed_graph import typed_model


@dataclass(frozen=True)
class Model:
    edges: tuple
    types: tuple
    sample: object
    labels: dict

    @property
    def p(self):
        return len(self.types)

    def null(self, i, j, given):
        return self.labels[min(i, j), max(i, j), tuple(sorted(given))]


def _verified(edges, types, sample, population):
    p = len(types)
    edges = tuple((int(i), int(j)) for i, j in edges)
    labels = {}
    for i, j in combinations(range(p), 2):
        others = sorted(set(range(p)) - {i, j})
        for order in range(3):
            for z in combinations(others, order):
                label = bool(population(i, j, z))
                if label != _d_separated(edges, i, j, z):
                    raise ValueError(f"unfaithful query {(i, j, z)}")
                labels[i, j, z] = label
    result = Model(edges, types, sample, labels)
    oracle = pc_stable(p, lambda i, j, z: float(result.null(i, j, z)), .05, 2)
    skeleton = {tuple(sorted(edge)) for edge in edges}
    if (skeleton != oracle.skeleton or _colliders(skeleton, edges=set(edges)) !=
            _colliders(skeleton, sepsets=oracle.sepsets)):
        raise ValueError("population PC-Stable failed to recover skeleton or colliders")
    return result


def _gaussian(seed, preferential):
    rng = np.random.default_rng(seed)
    p = 7
    # Two roots feed a collider. Each later vertex joins the connected DAG.
    order = rng.permutation(p).tolist()
    edges = [(order[0], order[2]), (order[1], order[2])]
    degree = np.array([1., 1., 2., 0., 0., 0., 0.])
    for child in range(3, p):
        probabilities = degree[:child] / degree[:child].sum() if preferential else None
        parents = rng.choice(child, size=int(rng.integers(1, 3)), replace=False, p=probabilities)
        for parent in parents:
            edges.append((order[parent], order[child]))
            degree[parent] += 1
            degree[child] += 1
    transform = [[Fraction(int(i == j)) for j in range(p)] for i in range(p)]
    for parent, child in edges:
        weight = Fraction(int(rng.choice([-1, 1]) * rng.integers(35, 86)), 100)
        transform[child] = [a + weight * b for a, b in zip(transform[child], transform[parent])]
    cov = [[sum(a * b for a, b in zip(x, y)) for y in transform] for x in transform]
    effects = np.asarray(transform, dtype=float)

    def population(i, j, z):
        return _population_query(cov, i, j, z).is_null

    def sample(n, rng):
        return rng.standard_normal((n, p)) @ effects.T

    return _verified(edges, ("continuous",) * p, sample, population)


def _ternary(mixed):
    # Integer probability numerators, denominator 100 per node. Rows index parent pairs.
    cpt = np.array([[88, 10, 2], [62, 32, 6], [27, 51, 22],
                    [57, 36, 7], [19, 63, 18], [6, 39, 55],
                    [21, 48, 31], [7, 32, 61], [2, 11, 87]], dtype=np.int64)
    edges = ((0, 2), (1, 2), (2, 3), (4, 3))
    states = np.array(list(product(range(3), repeat=5)))
    a, b, c, d, e = states.T
    mass = (np.array([22, 45, 33])[a] * np.array([37, 45, 18])[b] * np.array([37, 28, 35])[e]
            * cpt[3*a + b, c] * cpt[3*c + e, d])
    if mass.sum() != 100**5 or np.any(mass <= 0):
        raise ValueError("invalid ternary masses")

    def population(i, j, z):
        table = np.zeros((3,) * (len(z) + 2), dtype=np.int64)
        np.add.at(table, tuple(states[:, k] for k in (*z, i, j)), mass)
        # Products of two marginal counts can exceed int64.
        rows = table.reshape(-1, 3, 3).astype(object)
        return (rows * rows[:, :1, :1] == rows[:, :, :1] * rows[:, :1, :]).all()

    def sample(n, rng):
        data = states[rng.choice(len(states), n, p=mass / mass.sum())].astype(float)
        if mixed:
            # Categories are recoverable. Within-bin noise is independent.
            data[:, [0, 3, 4]] += rng.uniform(-.35, .35, size=(n, 3))
        return data

    types = ("continuous", "ordinal", "nominal", "continuous", "continuous") if mixed else ("ordinal",) * 5
    return _verified(edges, types, sample, population)


@lru_cache(maxsize=64)
def model(name, seed):
    if name in ("random_order", "preferential_attachment"):
        return _gaussian(seed, name == "preferential_attachment")
    if name in ("ordinal_collider", "mixed_collider"):
        return _ternary(name == "mixed_collider")
    if name in ("binary_fork", "mixed_sinks"):
        old = typed_model(name)
        types = tuple("nominal" if old.is_binary(i) else "continuous" for i in range(old.p))
        labels = {(q.i, q.j, q.z): q.is_null for q in old.query_bank}
        return _verified(old.edges, types, old.sample, lambda i, j, z: labels[i, j, z])
    raise ValueError(f"unknown discovery model {name}")
