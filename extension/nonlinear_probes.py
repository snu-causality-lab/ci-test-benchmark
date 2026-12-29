"""Check sampled nonlinear-graph p-values and classify warnings on fresh calls only."""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import gzip
from importlib.metadata import version
from io import StringIO
import json
from math import atanh, erfc, sqrt
from pathlib import Path
import warnings

import numpy as np
from scipy import stats

from extension import nonlinear_graphs as ng
from extension.summarize_networks import digest, require


ALPHA = .05
TOLERANCE = 1e-7


def endpoints(trace):
    """Sample the first and last answered calls of each reached order, once each."""
    positions = {}
    for pos, (_, _, given, p) in enumerate(trace):
        if p is not None:
            positions.setdefault(len(given), [pos, pos])[1] = pos
    for first, last in positions.values():
        yield trace[first]
        if last != first:
            yield trace[last]


def compare(recorded, value):
    require(0 <= recorded <= 1 and 0 <= value <= 1, "invalid p-value")
    error = abs(value - recorded)
    require(error <= TOLERANCE and (value > ALPHA) == (recorded > ALPHA),
            "p-value or decision disagreement")
    return error


def reference(method, columns, seed):
    """Call the two upstream libraries directly and recompute Fisher Z and GCM."""
    n = len(columns)
    x, y, z = columns[:, :1], columns[:, 1:2], columns[:, 2:]
    if method == "kci_causal_learn":
        from causallearn.utils.KCI.KCI import KCI_CInd, KCI_UInd

        if z.shape[1]:
            test = KCI_CInd(est_width="empirical", use_gp=False, approx=True)
            return float(test.compute_pvalue(x, y, z)[0])
        return float(KCI_UInd(est_width="empirical", approx=True).compute_pvalue(x, y)[0])
    if method == "rcot_causal_learn":
        from causallearn.utils.RCIT.RCIT import RCIT, RIT

        state = np.random.get_state()
        try:
            np.random.seed(int(np.random.default_rng(seed).integers(2**32, dtype=np.uint32)))
            if z.shape[1]:
                test = RCIT(approx="lpd4", num_f=100, num_f2=5, rcit=False)
                return float(test.compute_pvalue(x, y, z)[0])
            return float(RIT(approx="lpd4").compute_pvalue(x, y)[0])
        finally:
            np.random.set_state(state)
    if method in ("normal_score_fisher_z", "fisher_z"):
        if method == "normal_score_fisher_z":
            columns = stats.norm.ppf((stats.rankdata(columns, axis=0) - .5) / n)
        precision = np.linalg.inv(np.cov(columns.T))
        rho = abs(precision[0, 1]) / sqrt(precision[0, 0] * precision[1, 1])
        return 0. if rho >= 1 else erfc(atanh(rho) * sqrt((n - z.shape[1] - 3) / 2))
    require(method in ("gcm_linear", "gcm_krr"), "unknown method")
    targets = columns[:, :2] - columns[:, :2].mean(axis=0)
    residual = targets
    if z.shape[1] and method == "gcm_linear":
        q, _ = np.linalg.qr(z - z.mean(axis=0))
        residual = targets - q @ (q.T @ targets)
    elif z.shape[1]:
        normalized = stats.zscore(z, axis=0)
        dist = np.square(normalized[:, None] - normalized[None, :]).sum(axis=2)
        gram = np.exp(-dist / (2 * np.median(dist[dist > 0])))
        center = np.eye(n) - 1 / n
        kernel = center @ gram @ center
        residual = targets - kernel @ np.linalg.solve(kernel + n * .001 * np.eye(n), targets)
    product = residual[:, 0] * residual[:, 1]
    return erfc(abs(product.mean()) * sqrt(n / 2) / product.std())


def empty_counts():
    return dict(searches=0, orders=Counter(), calls=0, calls_with_warnings=0,
                categories=Counter(), messages=Counter(), max_runner_error=0., max_reference_error=0.)


def record_warnings(counts, notices):
    """Export only fixed categories and message labels. Never include the original text."""
    categories = {"DeprecationWarning", "PendingDeprecationWarning", "FutureWarning", "RuntimeWarning",
                  "UserWarning", "ConvergenceWarning", "LinAlgWarning", "ImportWarning"}
    labels = (("numpy_math", ("np.math", "numpy.math")),
              ("scalar_conversion", ("conversion of an array with ndim",)),
              ("matrix_subclass", ("matrix subclass", "np.matrix")),
              ("convergence", ("converg", "iteration limit")),
              ("ill_conditioned", ("ill-conditioned", "singular matrix")),
              ("invalid_value", ("invalid value", "mean of empty slice", "degrees of freedom")),
              ("divide_by_zero", ("divide by zero",)),
              ("overflow", ("overflow",)),
              ("other_deprecation", ("deprecat",)))
    counts["calls_with_warnings"] += int(bool(notices))
    for warning in notices:
        kind = warning.category.__name__
        counts["categories"][kind if kind in categories else "OtherWarning"] += 1
        message = str(warning.message).lower()
        label = next((label for label, tokens in labels if any(t in message for t in tokens)), "other")
        counts["messages"][label] += 1


def probe(task, data, search, counts):
    method = task["method"]
    transformed = method == "normal_score_fisher_z"
    inputs = ng.layers.normal_scores(data) if transformed else data
    adapter = "fisher_z" if transformed else method
    counts["searches"] += 1
    for i, j, z, recorded in endpoints(search["trace"]):
        seed = ng.seed_for(ng.PLAN["seed"], task["graph_id"], method, i, j, tuple(z))
        with warnings.catch_warnings(record=True) as notices, redirect_stdout(StringIO()):
            warnings.simplefilter("always")
            p = ng.run(adapter, inputs[:, i].copy(), inputs[:, j].copy(), inputs[:, z],
                       np.random.default_rng(seed))
        record_warnings(counts, notices)
        with warnings.catch_warnings(), redirect_stdout(StringIO()):
            warnings.simplefilter("ignore")
            direct = reference(method, data[:, [i, j, *z]], seed)
        counts["max_runner_error"] = max(counts["max_runner_error"], compare(recorded, p))
        counts["max_reference_error"] = max(counts["max_reference_error"], compare(recorded, direct))
        counts["orders"][len(z)] += 1
        counts["calls"] += 1


def verify(raw):
    require(all(version(k) == v for k, v in ng.PINS.items()), "backend mismatch")
    source, manifest = ng.source(), digest(ng.MANIFEST)
    methods = {m: empty_counts() for m in ng.PLAN["methods"]}
    for shard, task in enumerate(ng.schedule()):
        if task["rep"] != 0:
            continue
        with gzip.open(raw / f"{shard:04d}.json.gz", "rt") as f:
            record = json.load(f)
        expected = dict(task, shard=shard, source=source, manifest=manifest, versions=ng.PINS)
        require(all(record[k] == v for k, v in expected.items()), "shard mismatch")
        arcs, data, _ = ng.population(task)
        require(record["arcs"] == list(map(list, arcs)) and record["data_sha256"] == ng.data_digest(data),
                "sample mismatch")
        search, = [s for s in record["searches"] if s["alpha"] == ALPHA]
        probe(task, data, search, methods[task["method"]])
    require(all(t["calls"] > 0 for t in methods.values()), "method missing from checks")
    return dict(manifest=manifest, source=source, verifier=digest(Path(__file__)), alpha=ALPHA,
                sample="rep 0 per density and split, both models, first and last answered call per order",
                warning_scope="Sampled runner calls only. Original warnings were recorded as counts.",
                tolerance=TOLERANCE, decision_disagreements=0, methods=methods,
                searches=sum(t["searches"] for t in methods.values()),
                calls=sum(t["calls"] for t in methods.values()),
                warning_events=sum(sum(t["categories"].values()) for t in methods.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    print(json.dumps(verify(parser.parse_args().raw), indent=2, sort_keys=True, allow_nan=False))
