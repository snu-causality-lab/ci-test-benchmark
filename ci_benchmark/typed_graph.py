"""Fixed CI queries and PC-Stable for binary and mixed DAGs.

The mixed graph has a binary core and conditionally independent N(2b-1, 1)
leaves, where b is the leaf's binary parent. The finite joint masses of the
core are enumerated as integers on a common denominator. A binary endpoint
uses its own state as its signal. A Gaussian endpoint uses its parent's state.

A conditioned Gaussian leaf contributes a common positive factor times r**b
for r = exp(2x). The factor cancels, and r ranges over (0, infinity). For each
binary conditioning stratum, the determinant of the reweighted two-by-two
endpoint signal table has degree at most two in each ratio. The grid {1, 2, 3}
decides whether the determinant vanishes identically. A nonzero determinant
persists on an open set of positive probability. The two Gaussian emission
densities are linearly independent, so independence of the observed endpoints
is equivalent to the rank-one criterion for the signal table.
"""

from __future__ import annotations

import argparse
import json
import zlib
from collections import defaultdict
from dataclasses import asdict, dataclass
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
from math import prod
from pathlib import Path

import numpy as np
from scipy.special import softmax

from .flexible_crt import (
    LOCAL_BINARY_SETTINGS,
    LOCAL_KDE_SETTINGS,
    fit_local_binary,
    fit_local_kde,
)
from .graph import _d_separated, evaluate_workloads, fixed_queries
from .methods import METHODS, _crt, run
from .typed import CMIKNN_MIXED_BACKEND, CMIKNN_MIXED_CORE_SETTINGS, run_cmiknn_typed

# P(B=1 | parents) in hundredths and binary lexicographic order.
_CPTS = {
    "binary_fork": (
        ((), (37,)),
        ((), (57,)),
        ((0, 1), (10, 48, 71, 88)),
        ((2,), (19, 78)),
        ((1, 3), (15, 38, 66, 89)),
        ((0,), (27, 71)),
    ),
    "mixed_sinks": (
        ((), (39,)),
        ((), (53,)),
        ((0, 1), (14, 46, 69, 87)),
        ((1, 2), (19, 51, 72, 91)),
    ),
}
_GAUSSIAN_PARENTS = {"binary_fork": (), "mixed_sinks": (2, 3)}
_TYPED_FOLLOWUP = ("gfcm_author", "ffci_tetrad")
_METHODS_BY_MODEL = {
    "binary_fork": (
        "g2_stratified_asymptotic",
        "g2_stratified_perm",
        "crt_local_binary",
        "crt_oracle",
    ),
    "mixed_sinks": ("cmiknn_mixed_typed", "crt_local_typed", "crt_oracle"),
}


@dataclass(frozen=True)
class Query:
    i: int
    j: int
    z: tuple[int, ...]
    is_null: bool


@dataclass(frozen=True)
class TypedGraph:
    name: str
    edges: tuple[tuple[int, int], ...]
    states: np.ndarray
    probabilities: np.ndarray
    signal_nodes: tuple[int, ...]
    query_bank: tuple[Query, ...]

    @property
    def p(self):
        return len(self.signal_nodes)

    @property
    def num_binary(self):
        return self.states.shape[1]

    def is_binary(self, node):
        return node < self.num_binary

    def sample(self, n, rng):
        values = self.states[rng.choice(len(self.states), n, p=self.probabilities)]
        if self.p == self.num_binary:
            return values
        leaf_states = values[:, self.signal_nodes[self.num_binary :]]
        leaves = 2 * leaf_states - 1 + rng.standard_normal(leaf_states.shape)
        return np.column_stack((values, leaves))

    def posterior_signal(self, endpoint, given, z):
        """P(S_endpoint=1 | Z=z) under the finite Gaussian mixture."""
        if z.ndim != 2 or z.shape[1] != len(given) or not np.isfinite(z).all():
            raise ValueError("invalid conditioning inputs for typed oracle")
        log_weights = np.broadcast_to(
            np.log(self.probabilities), (len(z), len(self.states))
        ).copy()
        for values, node in zip(z.T, given, strict=True):
            signal = self.states[:, self.signal_nodes[node]]
            if self.is_binary(node):
                if not np.isin(values, (0, 1)).all():
                    raise ValueError("binary conditioning inputs must be zero or one")
                log_weights[values[:, None] != signal] = -np.inf
            else:
                log_weights += values[:, None] * (2 * signal - 1)
        weights = softmax(log_weights, axis=1)
        probability = weights @ self.states[:, self.signal_nodes[endpoint]]
        return np.clip(probability, 0, 1)

    def oracle(self, endpoint, given):
        previous = probability = None

        def sample_x_given_z(rng, z):
            nonlocal previous, probability
            if not np.array_equal(z, previous):
                previous = z.copy()
                probability = self.posterior_signal(endpoint, given, z)
            states = rng.binomial(1, probability)
            if self.is_binary(endpoint):
                return states
            return 2 * states - 1 + rng.standard_normal(len(z))

        return {"sample_x_given_z": sample_x_given_z}


def _masses(cpts):
    for state in product((0, 1), repeat=len(cpts)):
        conditional = []
        for value, (parents, table) in zip(state, cpts, strict=True):
            index = sum(
                state[parent] << bit for bit, parent in enumerate(reversed(parents))
            )
            p_one = table[index]
            conditional.append(p_one if value else 100 - p_one)
        yield state, prod(conditional)


def _population_is_null(masses, signal_nodes, i, j, given, num_binary):
    binary_given = tuple(node for node in given if node < num_binary)
    mixed_signals = tuple(signal_nodes[node] for node in given if node >= num_binary)
    a, b = signal_nodes[i], signal_nodes[j]
    for ratios in product((1, 2, 3), repeat=len(mixed_signals)):
        tables = defaultdict(lambda: [0, 0, 0, 0])
        for state, mass in masses:
            stratum = tuple(state[node] for node in binary_given)
            likelihood = prod(
                ratio
                for signal, ratio in zip(mixed_signals, ratios, strict=True)
                if state[signal]
            )
            tables[stratum][2 * state[a] + state[b]] += mass * likelihood
        if any(t[0] * t[3] != t[1] * t[2] for t in tables.values()):
            return False
    return True


@lru_cache(maxsize=None)
def typed_model(name):
    cpts, gaussian_parents = _CPTS[name], _GAUSSIAN_PARENTS[name]
    num_binary = len(cpts)
    signal_nodes = (*range(num_binary), *gaussian_parents)
    parent_sets = [parents for parents, _ in cpts] + [(p,) for p in gaussian_parents]
    edges = tuple(
        (parent, child)
        for child, parents in enumerate(parent_sets)
        for parent in parents
    )
    masses = tuple(_masses(cpts))
    total_mass = sum(mass for _, mass in masses)
    if total_mass != 100**num_binary or any(mass <= 0 for _, mass in masses):
        raise ValueError(f"invalid positive binary network: {name}")
    p = len(signal_nodes)
    queries = []
    for i, j in combinations(range(p), 2):
        others = sorted(set(range(p)) - {i, j})
        for order in range(len(others) + 1):
            for given in combinations(others, order):
                is_null = _population_is_null(
                    masses, signal_nodes, i, j, given, num_binary
                )
                if is_null != _d_separated(edges, i, j, given):
                    raise RuntimeError(
                        f"{name} disagrees with d-separation at {(i, j, given)}"
                    )
                queries.append(Query(i, j, given, is_null))
    states = np.array([state for state, _ in masses], dtype=np.int8)
    probabilities = np.array([mass / total_mass for _, mass in masses])
    for array in (states, probabilities):
        array.setflags(write=False)
    return TypedGraph(name, edges, states, probabilities, signal_nodes, tuple(queries))


def _test_query(method, model, data, seed, i, j, given):
    rng = np.random.default_rng([*seed, i, j, *given])
    x, y, z = data[:, i], data[:, j], data[:, given]
    if method == "cmiknn_mixed_typed":
        binary = tuple(model.is_binary(node) for node in (i, j, *given))
        pvalue = run_cmiknn_typed(x, y, z, rng, binary=binary)
    elif method == "crt_local_typed":
        fit = fit_local_binary if model.is_binary(i) else fit_local_kde
        pvalue = _crt(x, y, z, rng, None, fit_sampler=fit)
    else:
        truth = model.oracle(i, given) if METHODS[method].oracle else None
        binary = tuple(model.is_binary(node) for node in (i, j, *given)) if METHODS[method].typed else None
        pvalue = run(method, x, y, z, rng, truth=truth, binary=binary)
    if not 0 <= pvalue <= 1:
        raise RuntimeError(f"{method} returned an invalid p-value: {pvalue}")
    return float(pvalue)


def _method_details(method):
    if method == "cmiknn_mixed_typed":
        return {
            "backend": CMIKNN_MIXED_BACKEND,
            "settings": (
                "Declared binary or continuous type per graph node. "
                + CMIKNN_MIXED_CORE_SETTINGS
            ),
            "oracle": False,
        }
    if method == "crt_local_typed":
        return {
            "backend": "NumPy/SciPy",
            "settings": f"Binary X uses {LOCAL_BINARY_SETTINGS}. Continuous X uses {LOCAL_KDE_SETTINGS}.",
            "oracle": False,
        }
    spec = METHODS[method]
    return {"backend": spec.backend, "settings": spec.settings, "oracle": spec.oracle}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=tuple(_CPTS), required=True)
    parser.add_argument(
        "--methods", nargs="+", help="optional subset of the model's methods"
    )
    parser.add_argument("--n", type=int, default=120)
    parser.add_argument("--replicates", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--max-order", type=int, default=2)
    parser.add_argument("--per-class", type=int, default=3)
    parser.add_argument(
        "--output", type=Path, required=True, help="new JSON result file"
    )
    args = parser.parse_args(argv)

    model = typed_model(args.model)
    if not 0 <= args.max_order <= model.p - 2 or args.n < max(6, args.max_order + 4):
        parser.error(
            "conditioning-order cap or sample size is outside the supported range"
        )
    if (
        args.replicates < 1
        or args.per_class < 1
        or args.seed < 0
        or not 0 < args.alpha < 1
    ):
        parser.error(
            "require positive replicate and per-class counts, a nonnegative seed, and alpha in (0, 1)"
        )
    defaults = _METHODS_BY_MODEL[args.model]
    available = (*defaults, *_TYPED_FOLLOWUP)
    methods = args.methods if args.methods is not None else defaults
    if len(methods) != len(set(methods)) or not set(methods) <= set(available):
        parser.error(f"require unique methods from {', '.join(available)}")
    if args.output.exists():
        parser.error(f"output already exists at {args.output}")

    model_seed = zlib.crc32(model.name.encode())
    bank = fixed_queries(
        model, args.max_order, args.per_class, [args.seed, model_seed, 0]
    )
    details = {method: _method_details(method) for method in methods}
    rows = []
    for replicate in range(args.replicates):
        replicate_seed = [args.seed, model_seed, 1, replicate]
        data = model.sample(args.n, np.random.default_rng([*replicate_seed, 0]))
        digest = sha256(data.tobytes()).hexdigest()
        for method in methods:
            method_seed = [*replicate_seed, 1, zlib.crc32(method.encode())]

            def test(i, j, given):
                return _test_query(method, model, data, method_seed, i, j, given)

            workloads = evaluate_workloads(
                model, bank, test, args.alpha, args.max_order
            )
            rows.append(
                {
                    "graph": model.name,
                    "replicate": replicate,
                    "method": method,
                    "oracle": details[method]["oracle"],
                    "data_sha256": digest,
                    **workloads,
                }
            )

    output = {
        "schema_version": 2,
        "n": args.n,
        "replicates": args.replicates,
        "seed": args.seed,
        "observation": "binary_cpt"
        if model.p == model.num_binary
        else "conditional_gaussian_leaves",
        "alpha": args.alpha,
        "max_order": args.max_order,
        "per_class": args.per_class,
        "dag_edges": {model.name: model.edges},
        "node_types": [
            "binary" if model.is_binary(i) else "continuous" for i in range(model.p)
        ],
        "binary_cpts_hundredths": _CPTS[model.name],
        "gaussian_leaves": {
            "parents": _GAUSSIAN_PARENTS[model.name],
            "means": [-1, 1],
            "sd": 1,
        },
        "population_queries_verified": len(model.query_bank),
        "methods": methods,
        "method_details": details,
        "bank": {model.name: [asdict(query) for query in bank]},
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
