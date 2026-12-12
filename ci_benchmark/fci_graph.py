"""FCI on four observed nodes with latent confounding and known PAGs.

Both observed skeletons are chains A–B–C–D, with every Markov-equivalent
edge mark independently checked using unshielded colliders and witness MAGs.
In the double-collider graph, the arrowheads at B and C are compelled by
A–B–C and B–C–D. The outer marks vary between a MAG with directed outer
edges and the all-bidirected chain. In the noncollider chain, two oppositely
directed chains show that all marks vary. Their CI models are checked by
d-separation on DAG lifts of the proposed MAGs.

See Zhang (2008), DOI 10.1016/j.artint.2008.08.001, for the FCI orientation
rules and interpretation of invariant marks in a PAG.
"""

from __future__ import annotations

import argparse
import json
import zlib
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from fractions import Fraction
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from io import StringIO
from itertools import combinations
from pathlib import Path
from time import perf_counter, process_time

import numpy as np

from .graph import (
    Query,
    _counts,
    _d_separated,
    _monotone_observation,
    _oracle_for,
    _population_query,
    fixed_queries,
)
from .graph_metrics import sample_summary
from .methods import METHODS, run
from .metrics import write_table
from .runner import data_digest

_CAUSAL_LEARN = "0.1.4.8"
_REGISTERED_TEST = "ci_benchmark_fci"
_NODES = ("A", "B", "C", "D")
_CHAIN = ((0, 1), (1, 2), (2, 3))
_P = len(_NODES)
_ARROW = "arrow"
_TAIL = "tail"
_CIRCLE = "circle"

# Integer units are 1/100. L (4) is sampled but never observed by FCI.
_DAGS = {
    "latent_double_collider": (
        (4, 0, 3, 1, 2),
        ((0, 1, 73), (4, 1, 84), (4, 2, 91), (3, 2, -69)),
    ),
    "latent_noncollider_chain": (
        (4, 0, 1, 2, 3),
        ((4, 0, 72), (4, 1, -84), (1, 2, 68), (2, 3, 78)),
    ),
}
_MAG_WITNESSES = {
    "latent_double_collider": (
        ((_TAIL, _ARROW), (_ARROW, _ARROW), (_ARROW, _TAIL)),
        ((_ARROW, _ARROW), (_ARROW, _ARROW), (_ARROW, _ARROW)),
    ),
    "latent_noncollider_chain": (
        ((_TAIL, _ARROW),) * 3,
        ((_ARROW, _TAIL),) * 3,
    ),
}

QueryKey = tuple[int, int, tuple[int, ...]]
PAGEdge = tuple[int, int, str, str]


@dataclass(frozen=True)
class LatentSEM:
    name: str
    effects: np.ndarray
    observed_covariance: np.ndarray
    query_bank: tuple[Query, ...]
    pag_edges: tuple[PAGEdge, ...]

    def sample(self, n, rng):
        return rng.standard_normal((n, self.effects.shape[1])) @ self.effects.T


def _lift_mag(edge_marks):
    """Represent each bidirected edge of an observed witness by its own latent root."""
    edges = []
    for k, ((i, j), marks) in enumerate(zip(_CHAIN, edge_marks, strict=True)):
        if marks == (_ARROW, _ARROW):
            edges.extend(((_P + k, i), (_P + k, j)))
        elif marks == (_TAIL, _ARROW):
            edges.append((i, j))
        elif marks == (_ARROW, _TAIL):
            edges.append((j, i))
        else:
            raise ValueError("a directed or bidirected MAG witness is required")
    return tuple(edges)


def _checked_pag(model_name, queries):
    sepsets = {(i, j): [] for i, j in combinations(range(_P), 2)}
    for q in queries:
        if q.is_null:
            sepsets[q.i, q.j].append(q.z)
    if {pair for pair, sets in sepsets.items() if not sets} != set(_CHAIN):
        raise ValueError(
            "the observed CI model must entail the declared chain skeleton"
        )

    forced = set()
    for i, center, j in ((0, 1, 2), (1, 2, 3)):
        if all(center not in given for given in sepsets[i, j]):
            forced.update(((i, center, center), (center, j, center)))

    witnesses = _MAG_WITNESSES[model_name]
    for witness in witnesses:
        lift = _lift_mag(witness)
        if any(_d_separated(lift, q.i, q.j, q.z) != q.is_null for q in queries):
            raise ValueError(f"MAG witness has a different CI model for {model_name}")

    pag = []
    for k, (i, j) in enumerate(_CHAIN):
        marks = []
        for side, endpoint in enumerate((i, j)):
            witness_marks = {witness[k][side] for witness in witnesses}
            if (i, j, endpoint) in forced:
                if witness_marks != {_ARROW}:
                    raise ValueError("MAG witness contradicts an unshielded collider")
                marks.append(_ARROW)
            elif len(witness_marks) == 2:
                marks.append(_CIRCLE)
            else:
                raise ValueError("outer mark lacks proof of invariance or variability")
        pag.append((i, j, *marks))
    return tuple(pag)


@lru_cache(maxsize=None)
def latent_model(name):
    """Compute exact Gaussian CI labels and verify them against the full DAG."""
    topological, weighted = _DAGS[name]
    effects = [
        [Fraction(int(i == j)) for j in range(len(topological))]
        for i in range(len(topological))
    ]
    for child in topological:
        for parent, endpoint, weight in weighted:
            if endpoint == child:
                effects[child] = [
                    base + Fraction(weight, 100) * incoming
                    for base, incoming in zip(
                        effects[child], effects[parent], strict=True
                    )
                ]
    observed = effects[:_P]
    cov = [
        [sum(a * b for a, b in zip(x, y, strict=True)) for y in observed]
        for x in observed
    ]
    edges = tuple((parent, child) for parent, child, _ in weighted)
    queries = []
    for i, j in combinations(range(_P), 2):
        others = sorted(set(range(_P)) - {i, j})
        for order in range(len(others) + 1):
            for given in combinations(others, order):
                q = _population_query(cov, i, j, given)
                if q.is_null != _d_separated(edges, i, j, given):
                    raise ValueError(
                        f"SEM covariance and d-separation disagree for {(i, j, given)}"
                    )
                queries.append(q)
    pag = _checked_pag(name, queries)
    effects_array = np.array(observed, dtype=float)
    covariance = np.array(cov, dtype=float)
    effects_array.setflags(write=False)
    covariance.setflags(write=False)
    return LatentSEM(name, effects_array, covariance, tuple(queries), pag)


@lru_cache(maxsize=1)
def _fci_engine():
    try:
        installed = version("causal-learn")
    except PackageNotFoundError as error:
        raise ImportError(
            f"the FCI workload requires causal-learn=={_CAUSAL_LEARN}"
        ) from error
    if installed != _CAUSAL_LEARN:
        raise ImportError(
            f"the FCI workload requires causal-learn=={_CAUSAL_LEARN}, found {installed}"
        )

    from causallearn.search.ConstraintBased.FCI import fci
    from causallearn.utils.cit import CIT_Base, register_ci_test

    class BenchmarkCI(CIT_Base):
        def __init__(self, data, benchmark_call):
            super().__init__(data)
            self.method = _REGISTERED_TEST
            self.assert_input_data_is_valid()
            self.benchmark_call = benchmark_call

        def __call__(self, x, y, condition_set=None):
            left, right, given, _ = self.get_formatted_XYZ_and_cachekey(
                x, y, condition_set
            )
            return self.benchmark_call(left[0], right[0], tuple(given))

    register_ci_test(_REGISTERED_TEST, BenchmarkCI)
    return fci


class ConditioningLimitExceeded(ValueError):
    """FCI requested an order outside the benchmark's permitted CI queries."""


def _canonical_pag(graph):
    index = {name: i for i, name in enumerate(_NODES)}
    pag = []
    for edge in graph.get_graph_edges():
        i, j = [index[node.get_name()] for node in (edge.get_node1(), edge.get_node2())]
        left, right = [
            end.name.lower() for end in (edge.get_endpoint1(), edge.get_endpoint2())
        ]
        if not {left, right} <= {_ARROW, _TAIL, _CIRCLE}:
            raise ValueError("FCI returned an unrecognized endpoint mark")
        pag.append((i, j, left, right) if i < j else (j, i, right, left))
    if len({edge[:2] for edge in pag}) != len(pag):
        raise ValueError("FCI returned duplicate adjacencies")
    return tuple(sorted(pag))


def run_fci(data, test, alpha, *, fas_depth=2, max_order=2, max_path_length=-1):
    """Run FCI with a query-local cache and report actual query orders."""
    cache: dict[QueryKey, float] = {}
    calls_by_order = Counter()
    unique_attempts = 0

    def checked(i, j, given):
        nonlocal unique_attempts
        order = len(given)
        calls_by_order[order] += 1
        if order > max_order:
            raise ConditioningLimitExceeded(
                f"request {(i, j, given)} exceeds order {max_order}"
            )
        key = (i, j, given)
        if key not in cache:
            unique_attempts += 1
            value = float(test(i, j, given))
            if not 0 <= value <= 1:
                raise ValueError(f"invalid CI p-value for {key}: {value}")
            cache[key] = value
        return cache[key]

    start, cpu_start = perf_counter(), process_time()
    try:
        with redirect_stdout(StringIO()):
            graph, _ = _fci_engine()(
                data,
                independence_test_method=_REGISTERED_TEST,
                alpha=alpha,
                depth=fas_depth,
                max_path_length=max_path_length,
                verbose=False,
                show_progress=False,
                node_names=list(_NODES),
                benchmark_call=checked,
            )
        result = {"status": "ok", "pag_edges": _canonical_pag(graph)}
    except Exception as error:
        status = (
            "order_limit" if isinstance(error, ConditioningLimitExceeded) else "error"
        )
        result = {"status": status, "error": f"{type(error).__name__}: {error}"}
    result.update(
        query_count=sum(calls_by_order.values()),
        requests_by_order=dict(sorted(calls_by_order.items())),
        max_order_requested=max(calls_by_order, default=None),
        unique_attempts=unique_attempts,
        unique_completed=len(cache),
        wall_seconds=perf_counter() - start,
        cpu_seconds=process_time() - cpu_start,
    )
    return result


def verify_fci_oracle(model, alpha, **fci_options):
    truth = {(q.i, q.j, q.z): q.is_null for q in model.query_bank}

    def oracle(i, j, given):
        return float(truth[i, j, given])

    result = run_fci(
        model.sample(8, np.random.default_rng(0)), oracle, alpha, **fci_options
    )
    if result.get("pag_edges") != model.pag_edges:
        raise RuntimeError(
            f"population FCI disagrees with the independently checked PAG for {model.name}: {result}"
        )
    return result


def _pag_metrics(expected, predicted):
    def endpoint_set(edges):
        return {
            (i, j, side, mark)
            for i, j, left, right in edges
            for side, mark in enumerate((left, right))
        }

    adjacency_truth = {edge[:2] for edge in expected}
    adjacency_found = {edge[:2] for edge in predicted}
    shared = adjacency_truth & adjacency_found
    endpoints_truth, endpoints_found = endpoint_set(expected), endpoint_set(predicted)
    return {
        "adjacency": _counts(adjacency_truth, adjacency_found),
        "endpoints": _counts(endpoints_truth, endpoints_found),
        "arrowheads": _counts(
            {endpoint for endpoint in endpoints_truth if endpoint[-1] == _ARROW},
            {endpoint for endpoint in endpoints_found if endpoint[-1] == _ARROW},
        ),
        "shared_endpoints": 2 * len(shared),
        "wrong_endpoints_on_shared_adjacencies": sum(
            endpoint[:2] in shared for endpoint in endpoints_truth - endpoints_found
        ),
        "exact_pag": endpoints_truth == endpoints_found,
    }


def _fixed_workload(bank, test, alpha):
    start, cpu_start = perf_counter(), process_time()
    pvalues = []
    try:
        for q in bank:
            pvalues.append(test(q.i, q.j, q.z))
        null = [p <= alpha for p, q in zip(pvalues, bank, strict=True) if q.is_null]
        alt = [p <= alpha for p, q in zip(pvalues, bank, strict=True) if not q.is_null]
        result = {
            "status": "ok",
            "n_null": len(null),
            "n_alternative": len(alt),
            "type_i_error": sum(null) / len(null) if null else None,
            "power": sum(alt) / len(alt) if alt else None,
        }
    except Exception as error:
        result = {"status": "error", "error": f"{type(error).__name__}: {error}"}
    return {
        **result,
        "pvalues": pvalues,
        "wall_seconds": perf_counter() - start,
        "cpu_seconds": process_time() - cpu_start,
    }


def _query_test(model, data, method, seed, i, j, given):
    truth = (
        _oracle_for(model.observed_covariance, i, given)
        if METHODS[method].oracle
        else None
    )
    return run(
        method,
        data[:, i],
        data[:, j],
        data[:, given],
        np.random.default_rng([*seed, i, j, *given]),
        truth=truth,
    )


def _metric_values(row):
    live, fixed = row["fci"], row["fixed"]
    metrics = {
        "fci_completed": int(live["status"] == "ok"),
        "fixed_completed": int(fixed["status"] == "ok"),
        "fci_wall_seconds": live["wall_seconds"],
        "fci_cpu_seconds": live["cpu_seconds"],
        "fci_requests": live["query_count"],
        "fci_unique_attempts": live["unique_attempts"],
        "fci_unique_completed": live["unique_completed"],
        "max_order_requested": live["max_order_requested"],
        "fixed_wall_seconds": fixed["wall_seconds"],
        "fixed_cpu_seconds": fixed["cpu_seconds"],
    }
    if live["status"] == "ok":
        for kind in ("adjacency", "endpoints", "arrowheads"):
            metrics.update(
                {f"{kind}_{key}": value for key, value in live[kind].items()}
            )
        metrics.update(
            {
                "exact_pag": int(live["exact_pag"]),
                "shared_endpoints": live["shared_endpoints"],
                "wrong_endpoints_on_shared_adjacencies": live[
                    "wrong_endpoints_on_shared_adjacencies"
                ],
            }
        )
    if fixed["status"] == "ok":
        metrics.update(
            {"fixed_type_i": fixed["type_i_error"], "fixed_power": fixed["power"]}
        )
    return {name: value for name, value in metrics.items() if value is not None}


def _summarize(source):
    data = defaultdict(dict)
    digests = {}
    seen = set()
    expected = {
        (model, method, rep)
        for model in source["models"]
        for method in source["methods"]
        for rep in range(source["replicates"])
    }
    for row in source["rows"]:
        model, method, replicate = row["graph"], row["method"], row["replicate"]
        key = (model, method, replicate)
        if key in seen:
            raise ValueError(f"duplicate FCI replicate: {key}")
        seen.add(key)
        digest = row["data_sha256"]
        if not digest or digests.setdefault((model, replicate), digest) != digest:
            raise ValueError(f"unpaired FCI datasets: {(model, replicate)}")
        for metric, value in _metric_values(row).items():
            data[model, metric, method][replicate] = value
    if not expected or seen != expected:
        raise ValueError("incomplete FCI workload")

    report, paired = [], []
    by_metric = defaultdict(dict)
    for (model, metric, method), replicates in sorted(data.items()):
        mean, mcse = sample_summary(list(replicates.values()))
        report.append(
            {
                "graph": model,
                "n": source["n"],
                "observation": source["observation"],
                "alpha": source["alpha"],
                "metric": metric,
                "method": method,
                "attempted": source["replicates"],
                "included": len(replicates),
                "mean": mean,
                "mcse": mcse,
            }
        )
        by_metric[model, metric][method] = replicates
    for (model, metric), methods in sorted(by_metric.items()):
        for left, right in combinations(sorted(methods), 2):
            a, b = methods[left], methods[right]
            common = sorted(a.keys() & b.keys())
            if common:
                mean, mcse = sample_summary([a[rep] - b[rep] for rep in common])
                paired.append(
                    {
                        "graph": model,
                        "n": source["n"],
                        "observation": source["observation"],
                        "alpha": source["alpha"],
                        "metric": metric,
                        "method_a": left,
                        "method_b": right,
                        "both_included": len(common),
                        "mean_a_minus_b": mean,
                        "paired_mcse": mcse,
                    }
                )
    return report, paired


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    available = tuple(
        name
        for name, spec in METHODS.items()
        if "continuous" in spec.tracks and spec.min_dz == 0
    )
    parser.add_argument(
        "--models", nargs="+", choices=tuple(_DAGS), default=tuple(_DAGS)
    )
    parser.add_argument(
        "--methods", nargs="+", choices=available, default=("fisher_z", "gcm_krr")
    )
    parser.add_argument("--n", type=int, default=120)
    parser.add_argument("--replicates", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261212)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument(
        "--fas-depth", type=int, default=2, help="causal-learn's FAS-only depth cap"
    )
    parser.add_argument(
        "--max-path-length", type=int, default=-1, help="discriminating path cap"
    )
    parser.add_argument(
        "--max-order",
        type=int,
        default=2,
        help="maximum permitted CI conditioning size",
    )
    parser.add_argument(
        "--per-class",
        type=int,
        default=3,
        help="fixed query budget per truth class and order",
    )
    parser.add_argument(
        "--observation", choices=("identity", "monotone"), default="identity"
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="new raw JSON result file"
    )
    parser.add_argument("--summary", type=Path, help="new directory for summary CSVs")
    args = parser.parse_args(argv)

    if not 0 <= args.max_order <= _P - 2 or args.n <= args.max_order + 3:
        parser.error("require a permitted conditioning order and n > max-order + 3")
    if args.fas_depth < -1 or args.max_path_length < -1:
        parser.error("require FAS depth and path length of at least -1")
    if (
        args.replicates < 1
        or args.per_class < 1
        or args.seed < 0
        or not 0 < args.alpha < 1
    ):
        parser.error(
            "require positive replicate and per-class counts, a nonnegative seed and alpha in (0, 1)"
        )
    if len(set(args.models)) != len(args.models) or len(set(args.methods)) != len(
        args.methods
    ):
        parser.error("models and methods must be unique")
    if args.observation == "monotone" and any(
        METHODS[method].oracle for method in args.methods
    ):
        parser.error("the Gaussian oracle sampler requires identity observations")
    if args.output.exists() or (args.summary is not None and args.summary.exists()):
        parser.error("output paths must be new")

    options = {
        "fas_depth": args.fas_depth,
        "max_order": args.max_order,
        "max_path_length": args.max_path_length,
    }
    models = {name: latent_model(name) for name in args.models}
    _fci_engine()  # Verify the pinned implementation before generating benchmark replicates.
    verification = {
        name: verify_fci_oracle(model, args.alpha, **options)
        for name, model in models.items()
    }
    banks = {}
    rows = []
    for name, model in models.items():
        model_seed = zlib.crc32(name.encode())
        bank = fixed_queries(
            model, args.max_order, args.per_class, [args.seed, model_seed, 0]
        )
        banks[name] = [asdict(q) for q in bank]
        for replicate in range(args.replicates):
            seed = [args.seed, model_seed, 1, replicate]
            data = model.sample(args.n, np.random.default_rng([*seed, 0]))
            if args.observation == "monotone":
                data = _monotone_observation(data)
            digest = data_digest(data)
            for method in args.methods:
                method_seed = [*seed, 1, zlib.crc32(method.encode())]

                def test(i, j, given):
                    return _query_test(model, data, method, method_seed, i, j, given)

                fixed = _fixed_workload(bank, test, args.alpha)
                live = run_fci(data, test, args.alpha, **options)
                if live["status"] == "ok":
                    live.update(_pag_metrics(model.pag_edges, live["pag_edges"]))
                rows.append(
                    {
                        "graph": name,
                        "replicate": replicate,
                        "method": method,
                        "oracle": METHODS[method].oracle,
                        "data_sha256": digest,
                        "fixed": fixed,
                        "fci": live,
                    }
                )

    output = {
        "schema_version": 1,
        "backend": f"causal-learn=={_CAUSAL_LEARN}",
        "observed_nodes": _NODES,
        "models": args.models,
        "methods": args.methods,
        "method_details": {
            method: {
                "backend": METHODS[method].backend,
                "settings": METHODS[method].settings,
                "oracle": METHODS[method].oracle,
            }
            for method in args.methods
        },
        "n": args.n,
        "replicates": args.replicates,
        "seed": args.seed,
        "alpha": args.alpha,
        "observation": args.observation,
        "per_class": args.per_class,
        **options,
        "cost_mode": "FCI loaded before timing, independent per-run cache of canonical CI queries",
        "query_accounting": "Requests include rejected over-cap queries. Unique attempts count calls to the CI method.",
        "summary_policy": "Completion uses all assigned replicates. Endpoint scores use successful FCI runs. Paired scores use datasets contributing to both methods.",
        "model_details": {
            name: {
                "latent_nodes": ["L"],
                "weighted_edges_hundredths": _DAGS[name][1],
                "population_queries_verified": len(model.query_bank),
                "pag_edges": model.pag_edges,
                "mag_witness_endpoint_marks": _MAG_WITNESSES[name],
                "population_fci": verification[name],
            }
            for name, model in models.items()
        },
        "bank": banks,
        "rows": rows,
    }
    with args.output.open("x") as stream:
        json.dump(output, stream, indent=2, allow_nan=False)
        stream.write("\n")
    if args.summary is not None:
        summary, paired = _summarize(output)
        args.summary.mkdir(parents=True, exist_ok=False)
        write_table(args.summary / "fci-metrics.csv", summary)
        if paired:
            write_table(args.summary / "fci-paired-differences.csv", paired)
    return int(
        any(row[phase]["status"] != "ok" for row in rows for phase in ("fixed", "fci"))
    )


if __name__ == "__main__":
    raise SystemExit(main())
