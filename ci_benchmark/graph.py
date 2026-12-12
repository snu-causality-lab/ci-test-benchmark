"""Fixed queries and PC-Stable skeleton discovery on known Gaussian DAGs."""

from __future__ import annotations

import argparse
from hashlib import sha256
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import json
from math import sqrt
from pathlib import Path
from time import perf_counter, process_time
import zlib

import numpy as np

from .methods import METHODS, run


_GRAPH_EDGES = {
    "fork_diamond": (
        (0, 1, 72),
        (0, 2, -84),
        (1, 3, 65),
        (2, 3, 91),
        (3, 5, -78),
        (4, 5, 73),
    ),
    "chain_collider": (
        (0, 1, 66),
        (1, 2, -81),
        (2, 4, 91),
        (3, 4, 69),
        (3, 5, -77),
        (4, 5, 87),
    ),
}
_P = 6


def _monotone_observation(data):
    # Strictly increasing coordinate maps preserve all CI relations.
    observed = data.copy()
    increasing_cubic = data[:, 0::2]
    observed[:, 0::2] = increasing_cubic + 0.8 * increasing_cubic**3
    observed[:, 1::2] = np.arcsinh(2.5 * data[:, 1::2])
    return observed


@dataclass(frozen=True)
class Query:
    i: int
    j: int
    z: tuple[int, ...]
    is_null: bool
    population_rho: float


@dataclass(frozen=True)
class GraphModel:
    name: str
    edges: tuple[tuple[int, int], ...]
    total_effects: np.ndarray
    query_bank: tuple[Query, ...]

    @property
    def p(self):
        return len(self.total_effects)

    def sample(self, n, rng):
        return rng.standard_normal((n, self.p)) @ self.total_effects.T


def _solve_exact(matrix, rhs):
    """Eliminate a positive definite principal submatrix over the rationals."""
    rows = [list(row) + [value] for row, value in zip(matrix, rhs, strict=True)]
    for k, pivot_row in enumerate(rows):
        pivot = pivot_row[k]
        rows[k] = pivot_row = [value / pivot for value in pivot_row]
        for i, row in enumerate(rows):
            if i != k:
                rows[i] = [
                    value - row[k] * coefficient
                    for value, coefficient in zip(row, pivot_row, strict=True)
                ]
    return [row[-1] for row in rows]


def _population_query(covariance, i, j, given):
    matrix = [[covariance[a][b] for b in given] for a in given]
    coefficient_i = _solve_exact(matrix, [covariance[a][i] for a in given])
    coefficient_j = _solve_exact(matrix, [covariance[a][j] for a in given])
    cross = covariance[i][j] - sum(
        covariance[i][a] * b for a, b in zip(given, coefficient_j, strict=True)
    )
    var_i = covariance[i][i] - sum(
        covariance[i][a] * b for a, b in zip(given, coefficient_i, strict=True)
    )
    var_j = covariance[j][j] - sum(
        covariance[j][a] * b for a, b in zip(given, coefficient_j, strict=True)
    )
    return Query(i, j, given, cross == 0, float(cross) / sqrt(float(var_i * var_j)))


def _d_separated(edges, i, j, given):
    """Reachability in the moral graph of the query's ancestor subgraph."""
    ancestors = {i, j, *given}
    frontier = set(ancestors)
    while frontier:
        node = frontier.pop()
        new_parents = {a for a, b in edges if b == node} - ancestors
        ancestors.update(new_parents)
        frontier.update(new_parents)

    neighbors = {node: set() for node in ancestors}
    for node in ancestors:
        parents = [a for a, b in edges if b == node]
        for parent in parents:
            neighbors[node].add(parent)
            neighbors[parent].add(node)
        for a, b in combinations(parents, 2):
            neighbors[a].add(b)
            neighbors[b].add(a)
    visited = {i, *given}
    frontier = {i}
    while frontier:
        node = frontier.pop()
        if node == j:
            return False
        fresh = neighbors[node] - visited
        visited.update(fresh)
        frontier.update(fresh)
    return True


@lru_cache(maxsize=None)
def graph_model(name):
    """Build a fixed SEM and verify every rational Gaussian null against d-separation."""
    weighted_edges = _GRAPH_EDGES[name]
    edges = tuple((parent, child) for parent, child, _ in weighted_edges)
    total_effects = [[Fraction(int(i == j)) for j in range(_P)] for i in range(_P)]
    for child in range(_P):
        for parent, endpoint, weight in weighted_edges:
            if endpoint == child:
                total_effects[child] = [
                    base + Fraction(weight, 100) * incoming
                    for base, incoming in zip(
                        total_effects[child], total_effects[parent], strict=True
                    )
                ]
    covariance = [
        [sum(a * b for a, b in zip(x, y, strict=True)) for y in total_effects]
        for x in total_effects
    ]
    queries = []
    for i, j in combinations(range(_P), 2):
        others = sorted(set(range(_P)) - {i, j})
        for order in range(len(others) + 1):
            for given in combinations(others, order):
                query = _population_query(covariance, i, j, given)
                if query.is_null != _d_separated(edges, i, j, given):
                    raise RuntimeError(
                        f"Population CI and d-separation disagree for {name} at {(i, j, given)}"
                    )
                queries.append(query)
    effects_array = np.array(total_effects, dtype=float)
    effects_array.setflags(write=False)
    return GraphModel(name, edges, effects_array, tuple(queries))


def fixed_queries(model, max_order, per_class, seed):
    """Choose equal null and alternative counts at each represented order."""
    rng = np.random.default_rng(seed)
    bank = []
    for order in range(max_order + 1):
        candidates = [
            [
                query
                for query in model.query_bank
                if len(query.z) == order and query.is_null == label
            ]
            for label in (True, False)
        ]
        count = min(per_class, len(candidates[0]), len(candidates[1]))
        for group in candidates:
            bank.extend(
                group[k] for k in sorted(rng.choice(len(group), count, replace=False))
            )
    return tuple(bank)


@dataclass(frozen=True)
class PCResult:
    skeleton: frozenset[tuple[int, int]]
    sepsets: dict[tuple[int, int], tuple[int, ...]]
    calls_by_order: tuple[int, ...]


def pc_stable(p, test, alpha, max_order):
    """Replay one deterministic PC-Stable skeleton search using a CI callback."""
    skeleton = set(combinations(range(p), 2))
    sepsets = {}
    calls_by_order = [0] * (max_order + 1)
    for order in range(max_order + 1):
        neighbors = [set() for _ in range(p)]
        for i, j in skeleton:
            neighbors[i].add(j)
            neighbors[j].add(i)
        for i, j in sorted(skeleton):
            candidates = set(combinations(sorted(neighbors[i] - {j}), order))
            candidates.update(combinations(sorted(neighbors[j] - {i}), order))
            for given in sorted(candidates):
                calls_by_order[order] += 1
                if test(i, j, given) > alpha:
                    sepsets[i, j] = given
                    break
        skeleton.difference_update(sepsets)
        if calls_by_order[order] == 0:
            break
    return PCResult(frozenset(skeleton), sepsets, tuple(calls_by_order))


def _colliders(skeleton, *, edges=None, sepsets=None):
    """Report unshielded triples oriented as colliders by a DAG or a separator."""
    neighbors = {}
    for i, j in skeleton:
        neighbors.setdefault(i, set()).add(j)
        neighbors.setdefault(j, set()).add(i)
    colliders = set()
    for center, adjacent in neighbors.items():
        for i, j in combinations(sorted(adjacent), 2):
            if (i, j) in skeleton:
                continue
            if edges is not None:
                joint = (i, center) in edges and (j, center) in edges
            else:
                joint = (i, j) in sepsets and center not in sepsets[i, j]
            if joint:
                colliders.add((i, center, j))
    return colliders


def _counts(expected, observed):
    tp, fp, fn = (
        len(expected & observed),
        len(observed - expected),
        len(expected - observed),
    )
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": tp / (tp + fp) if observed else None,
        "recall": tp / (tp + fn) if expected else None,
    }


def _oracle_for(covariance, i, given):
    covariance_z = covariance[np.ix_(given, given)]
    coefficients = np.linalg.solve(covariance_z, covariance[list(given), i])
    sigma = sqrt(covariance[i, i] - coefficients @ covariance[list(given), i])

    def sample_x_given_z(rng, z):
        return z @ coefficients + sigma * rng.standard_normal(len(z))

    return {"sample_x_given_z": sample_x_given_z}


def _evaluate(model, data, bank, method_id, alpha, max_order, replicate_seed):
    covariance = model.total_effects @ model.total_effects.T
    method_seed = zlib.crc32(method_id.encode())
    is_oracle = METHODS[method_id].oracle

    def test(i, j, given):
        query_seed = np.random.SeedSequence(
            [*replicate_seed, method_seed, i, j, *given]
        )
        truth = _oracle_for(covariance, i, given) if is_oracle else None
        return run(
            method_id,
            data[:, i],
            data[:, j],
            data[:, given],
            np.random.default_rng(query_seed),
            truth=truth,
        )

    return evaluate_workloads(model, bank, test, alpha, max_order)


def evaluate_workloads(model, bank, test, alpha, max_order):
    """Evaluate a frozen query bank and timed PC-Stable using the same CI callback."""
    fixed = {"status": "error"}
    fixed_wall, fixed_cpu = perf_counter(), process_time()
    try:
        values = [test(query.i, query.j, query.z) for query in bank]
        nulls = sum(query.is_null for query in bank)
        false_rejections = sum(
            query.is_null and p <= alpha for query, p in zip(bank, values, strict=True)
        )
        true_rejections = sum(
            not query.is_null and p <= alpha
            for query, p in zip(bank, values, strict=True)
        )
        alternatives = len(bank) - nulls
        fixed = {
            "status": "ok",
            "n_null": nulls,
            "n_alternative": alternatives,
            "false_rejections": false_rejections,
            "true_rejections": true_rejections,
            "type_i_error": false_rejections / nulls if nulls else None,
            "power": true_rejections / alternatives if alternatives else None,
            "pvalues": values,
        }
    except Exception as error:
        fixed["error"] = f"{type(error).__name__}: {error}"
    fixed.update(
        wall_seconds=perf_counter() - fixed_wall, cpu_seconds=process_time() - fixed_cpu
    )

    live = {"status": "error"}
    live_wall, live_cpu = perf_counter(), process_time()
    try:
        result = pc_stable(model.p, test, alpha, max_order)
        expected = {tuple(sorted(edge)) for edge in model.edges}
        expected_colliders = _colliders(expected, edges=set(model.edges))
        predicted_colliders = _colliders(result.skeleton, sepsets=result.sepsets)
        metrics = _counts(expected, result.skeleton)
        live = {
            "status": "ok",
            "skeleton": metrics,
            "skeleton_shd": metrics["fp"] + metrics["fn"],
            "unshielded_colliders": _counts(expected_colliders, predicted_colliders),
            "query_count": sum(result.calls_by_order),
            "calls_by_order": result.calls_by_order,
            "edges": sorted(result.skeleton),
            "colliders": sorted(predicted_colliders),
            "separating_sets": [
                [i, j, given] for (i, j), given in sorted(result.sepsets.items())
            ],
        }
    except Exception as error:
        live["error"] = f"{type(error).__name__}: {error}"
    live.update(
        wall_seconds=perf_counter() - live_wall, cpu_seconds=process_time() - live_cpu
    )
    return {"fixed": fixed, "pc_stable": live}


def _parser():
    available = tuple(
        name
        for name, method in METHODS.items()
        if "continuous" in method.tracks and method.min_dz == 0
    )
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--models", nargs="+", choices=tuple(_GRAPH_EDGES), default=tuple(_GRAPH_EDGES)
    )
    parser.add_argument(
        "--methods", nargs="+", choices=available, default=("fisher_z", "gcm_linear")
    )
    parser.add_argument("--n", type=int, default=96, help="rows per dataset")
    parser.add_argument(
        "--replicates", type=int, default=4, help="independent datasets per graph"
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20261212,
        help="root seed for datasets, bank and tests",
    )
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument(
        "--max-order",
        type=int,
        default=2,
        help="conditioning order cap for both workloads",
    )
    parser.add_argument(
        "--per-class",
        type=int,
        default=4,
        help="fixed queries per null/alternative class and order",
    )
    parser.add_argument(
        "--observation",
        choices=("identity", "monotone"),
        default="identity",
        help="report Gaussian or componentwise monotone observed values",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="new JSON result file"
    )
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if not 0 <= args.max_order <= _P - 2 or args.n <= args.max_order + 3:
        parser.error(f"require max-order in 0–{_P - 2} and n > max-order + 3")
    if (
        args.replicates < 1
        or args.per_class < 1
        or args.seed < 0
        or not 0 < args.alpha < 1
    ):
        parser.error(
            "require positive replicates and per-class, a nonnegative seed, and alpha in (0, 1)"
        )
    if len(set(args.models)) != len(args.models) or len(set(args.methods)) != len(
        args.methods
    ):
        parser.error("models and methods must each be unique")
    if args.observation == "monotone" and any(
        METHODS[method].oracle for method in args.methods
    ):
        parser.error("the Gaussian oracle requires identity observations")
    if args.output.exists():
        parser.error(f"output already exists at {args.output}")

    banks = {}
    rows = []
    for name in args.models:
        model = graph_model(name)
        model_seed = zlib.crc32(name.encode())
        bank = fixed_queries(
            model, args.max_order, args.per_class, [args.seed, model_seed, 0]
        )
        banks[name] = [query.__dict__ for query in bank]
        for rep in range(args.replicates):
            replicate_seed = [args.seed, model_seed, 1, rep]
            data = model.sample(args.n, np.random.default_rng([*replicate_seed, 0]))
            if args.observation == "monotone":
                data = _monotone_observation(data)
            digest = sha256(data.tobytes()).hexdigest()
            for method in args.methods:
                row = _evaluate(
                    model,
                    data,
                    bank,
                    method,
                    args.alpha,
                    args.max_order,
                    [*replicate_seed, 1],
                )
                rows.append(
                    {
                        "graph": name,
                        "replicate": rep,
                        "method": method,
                        "oracle": METHODS[method].oracle,
                        "data_sha256": digest,
                        **row,
                    }
                )
    output = {
        "schema_version": 2,
        "n": args.n,
        "replicates": args.replicates,
        "seed": args.seed,
        "observation": args.observation,
        "alpha": args.alpha,
        "max_order": args.max_order,
        "per_class": args.per_class,
        "weighted_edges_hundredths": {name: _GRAPH_EDGES[name] for name in args.models},
        "methods": args.methods,
        "bank": banks,
        "rows": rows,
    }
    with args.output.open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return int(
        any(
            row[phase]["status"] != "ok"
            for row in rows
            for phase in ("fixed", "pc_stable")
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
