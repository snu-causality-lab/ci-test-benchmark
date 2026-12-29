"""Compare three prediction-based GCM choices on the paired linear null designs."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np
from scipy.spatial.distance import cdist, pdist, squareform
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import lasso_path
from threadpoolctl import threadpool_info

from ci_benchmark.methods import _center_kernel, _gcm_pvalue
from ci_benchmark.runner import data_digest, peak_rss_mib
from extension import gcm_cv as prior
from extension.challenge import ROOT, check
from extension.kci_dimension import digest


MANIFEST = ROOT / "suites/gcm-model.json"
CV = ROOT / "results/paired-grid/cv/summary.json"
PLAN = json.loads(MANIFEST.read_bytes())
KERNEL = [(w, p) for w in PLAN["width_factors"] for p in PLAN["penalties"]]
SPARSE = PLAN["lasso_fractions"]
LABELS = [f"rbf_{w}_{p}" for w, p in KERNEL] + [f"lasso_{f}" for f in SPARSE]
GROUPS = {"median": range(len(prior.PENALTIES)), "kernel": range(len(KERNEL)),
          "lasso": range(len(KERNEL), len(LABELS)), "combined": range(len(LABELS))}
VERSIONS = prior.prior.grid.PLAN["versions"]
LOSSES = tuple(f"mse_{t}_{label}" for label in LABELS for t in ("x", "y"))
RESULTS = tuple(f"{name}_{key}" for name in GROUPS for key in ("x", "y", "p"))
HEADER = ("dz", "case", "rep", "data_sha256", "fold_seed", "status", "wall_s", "cpu_s",
          "peak_mib", "warnings", "convergence", *LOSSES, *RESULTS)


def source():
    paths = (MANIFEST, CV, Path(__file__), ROOT / "docs/gcm-model-plan.md")
    return sha256((prior.source() + "".join(map(digest, paths))).encode()).hexdigest()


def schedule():
    tasks = prior.schedule()
    check(digest(prior.MANIFEST) == PLAN["cv_manifest"] and digest(CV) == PLAN["cv_summary"]
          and prior.source() == json.loads(CV.read_bytes())["source"], "changed CV study")
    check(all(PLAN[k] == prior.PLAN[k] for k in ("n", "dimensions", "cases", "seed", "alpha",
                                                 "null_draws", "bootstrap", "block", "folds", "penalties"))
          and PLAN["width_factors"] == [1., .5, 2.] and SPARSE == [2.**-k for k in range(1, 6)],
          "different sample or candidates")
    return tasks


def lasso(z, response):
    features = np.asfortranarray(z)
    coefs = []
    for target in response.T:
        maximum = np.abs(features.T @ target).max() / len(z)
        check(maximum > 0, "undefined lasso penalty scale")
        alphas = maximum * np.asarray(SPARSE)
        actual, beta, _ = lasso_path(features, np.ascontiguousarray(target), alphas=alphas, precompute=False,
                                     max_iter=PLAN["max_iter"], tol=PLAN["tol"], selection="cyclic")
        check(np.array_equal(actual, alphas), "changed lasso penalty order")
        coefs.append(beta)
    return np.stack(coefs, axis=2)


def fit(z, targets, val=None, selected=None):
    """Return validation predictions or, for a full refit, selected in-sample residuals."""
    train = np.ones(len(z), dtype=bool)
    if val is not None:
        train[val] = False
    features = z[train]
    sd = features.std(axis=0)
    scaled = (z - features.mean(axis=0)) / np.where(sd > 0, sd, 1.)
    a = scaled[train]
    mean = targets[train].mean(axis=0)
    response = targets[train] - mean
    distances = pdist(a, "sqeuclidean")
    width2 = np.median(distances[distances > 0]) if np.any(distances > 0) else 1.
    square = squareform(distances)
    if val is not None:
        cross_d = cdist(scaled[val], a, "sqeuclidean")
    values = {}
    for w in PLAN["width_factors"]:
        factor = -.5 / (width2 * w**2)
        gram = np.exp(factor * square)
        kernel = _center_kernel(gram)
        if val is not None:
            cross = np.exp(factor * cross_d)
            cross = cross - gram.mean(axis=0) - cross.mean(axis=1, keepdims=True) + gram.mean()
        for p in PLAN["penalties"]:
            j = KERNEL.index((w, p))
            if selected is None or j in selected:
                weights = prior.solve(kernel, response, p)
                values[j] = mean + cross @ weights if val is not None else len(a) * p * weights
    coef = lasso(a, response)
    for k in range(len(SPARSE)):
        j = len(KERNEL) + k
        if selected is None or j in selected:
            beta = coef[:, k]
            values[j] = mean + scaled[val] @ beta if val is not None else response - a @ beta
    return values


def choose(losses):
    check(losses.shape == (len(LABELS), 2) and np.isfinite(losses).all() and losses.min() >= 0,
          "invalid validation error")
    return {name: tuple(group[int(j)] for j in losses[list(group)].argmin(axis=0))
            for name, group in GROUPS.items()}


def evaluate(x, y, z, rep):
    targets = np.column_stack((x, y))
    losses = np.zeros((len(LABELS), 2))
    for val in prior.folds(rep, len(z)):
        for j, prediction in fit(z, targets, val).items():
            losses[j] += ((prediction - targets[val])**2).sum(axis=0)
    losses /= len(z)
    choices = choose(losses)
    residuals = fit(z, targets, selected={j for pair in choices.values() for j in pair})
    results = {}
    for name, (a, b) in choices.items():
        p = float(_gcm_pvalue(np.column_stack((residuals[a][:, 0], residuals[b][:, 1]))))
        check(0 <= p <= 1, "invalid p-value")
        results[name] = (a, b, p)
    return losses, results


def trial(d, case, rep):
    data, _ = prior.prior.draws.draw(case, rep, d)
    h = data_digest(*data)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            losses, results = evaluate(*data, rep)
            extra = [*map(float, losses.ravel()), *(v for values in results.values() for v in values)]
            status = "ok"
        except (ArithmeticError, np.linalg.LinAlgError, RuntimeError, ValueError) as exc:
            status, extra = type(exc).__name__, [None] * (len(LOSSES) + len(RESULTS))
        wall, cpu = perf_counter() - start, process_time() - cpu
    check(data_digest(*data) == h, "changed sample")
    return (d, case, rep, h, prior.fold_seed(rep), status, wall, cpu, peak_rss_mib(), len(notices),
            sum(issubclass(w.category, ConvergenceWarning) for w in notices), *extra)


def metadata(task, checksum, code):
    return dict(mode="gcm-model", task=list(task), sha256=checksum, source=code, **VERSIONS)


def execute(raw, index):
    check(len(os.sched_getaffinity(0)) == 1 and all(p["num_threads"] == 1 for p in threadpool_info()),
          "one CPU and one numerical thread required")
    check(platform.python_version() == VERSIONS["python"]
          and all(version(k) == v for k, v in VERSIONS["packages"].items()), "different environment")
    tasks = schedule()
    check(0 <= index < len(tasks), "invalid index")
    d, start = tasks[index]
    code = source()
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "existing shard")
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        for rep in range(start, start + PLAN["block"]):
            for case in (rep % 2, 1 - rep % 2):
                writer.writerow(trial(d, case, rep))
    path.with_suffix(".partial").rename(path)
    with path.with_suffix(".json").open("x") as f:
        json.dump(metadata(tasks[index], digest(path), code), f)
    print(index, d, start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    execute(**vars(parser.parse_args()))
