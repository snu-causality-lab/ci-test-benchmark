"""Select each kernel ridge penalty by prediction error on paired linear CI nulls."""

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
from scipy import linalg
from scipy.spatial.distance import cdist, pdist, squareform
from threadpoolctl import threadpool_info

from ci_benchmark.methods import _center_kernel, _gcm_krr, _gcm_pvalue, _rbf_kernel, _standardize_columns
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import paired_grid as prior
from extension.challenge import ROOT, check
from extension.kci_dimension import digest


MANIFEST = ROOT / "suites/gcm-cv.json"
GRID = ROOT / "results/paired-grid/summary.json"
PLAN = json.loads(MANIFEST.read_bytes())
PENALTIES = PLAN["penalties"]
LOSSES = tuple(f"mse_{target}_{p}" for p in PENALTIES for target in ("x", "y"))
FIXED = tuple(f"fixed_{p}" for p in PENALTIES)
HEADER = ("dz", "case", "rep", "data_sha256", "fold_seed", "status", "p", "wall_s", "cpu_s",
          "peak_mib", "warnings", "penalty_x", "penalty_y", *LOSSES, *FIXED)


def source():
    files = (MANIFEST, GRID, Path(__file__), ROOT / "docs/gcm-cv-plan.md")
    return sha256((prior.source() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    tasks = prior.schedule()
    check(digest(prior.MANIFEST) == PLAN["grid_manifest"] and digest(GRID) == PLAN["grid_summary"]
          and prior.source() == json.loads(GRID.read_bytes())["source"], "different original grid")
    check(all(PLAN[key] == prior.PLAN[key] for key in ("n", "dimensions", "cases", "seed", "alpha",
                                                      "null_draws", "bootstrap", "block"))
          and PLAN["folds"] == 5 and PENALTIES == prior.grid.PLAN["grid"]["gcm_krr"], "different CV design")
    return tasks


def fold_seed(rep):
    return seed_for(PLAN["seed"], "gcm-cv-folds", rep)


def folds(rep, n):
    order = np.random.default_rng(fold_seed(rep)).permutation(n)
    return np.array_split(order, PLAN["folds"])


def solve(kernel, targets, ridge):
    matrix = kernel.copy()
    matrix.flat[:: len(kernel) + 1] += len(kernel) * ridge
    return linalg.cho_solve(linalg.cho_factor(matrix), targets)


def predict(z, targets, val):
    train = np.ones(len(z), dtype=bool)
    train[val] = False
    a = z[train]
    scale = a.std(axis=0)
    scaled = (z - a.mean(axis=0)) / np.where(scale > 0, scale, 1.)
    d = pdist(scaled[train], "sqeuclidean")
    width2 = np.median(d[d > 0]) if np.any(d > 0) else 1.
    gram = np.exp(-.5 * squareform(d) / width2)
    cross = np.exp(-.5 * cdist(scaled[val], scaled[train], "sqeuclidean") / width2)
    cross = cross - gram.mean(axis=0) - cross.mean(axis=1, keepdims=True) + gram.mean()
    centered = _center_kernel(gram)
    mean = targets[train].mean(axis=0)
    response = targets[train] - mean
    return np.stack([mean + cross @ solve(centered, response, p) for p in PENALTIES])


def choose(losses):
    check(losses.shape == (len(PENALTIES), 2) and np.isfinite(losses).all() and (losses >= 0).all(),
          "invalid prediction losses")
    return tuple(map(int, losses.argmin(axis=0)))


def refit(z, targets, choices):
    kernel = _center_kernel(_rbf_kernel(_standardize_columns(z)))
    standardized = _standardize_columns(targets)
    residuals = np.empty_like(standardized)
    for j in sorted(set(choices)):
        cols = np.flatnonzero(np.asarray(choices) == j)
        residuals[:, cols] = len(z) * PENALTIES[j] * solve(kernel, standardized[:, cols], PENALTIES[j])
    return float(_gcm_pvalue(residuals))


def evaluate(x, y, z, rep):
    targets = np.column_stack((x, y))
    losses = np.zeros((len(PENALTIES), 2))
    for val in folds(rep, len(z)):
        losses += ((predict(z, targets, val) - targets[val]) ** 2).sum(axis=1)
    losses /= len(z)
    choices = choose(losses)
    return refit(z, targets, choices), choices, losses


def trial(d, case, rep):
    data, _ = prior.draws.draw(case, rep, d)
    h = data_digest(*data)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            p, choices, losses = evaluate(*data, rep)
            if not 0 <= p <= 1:
                raise FloatingPointError("invalid p-value")
            extra = [*(PENALTIES[j] for j in choices), *map(float, losses.ravel())]
            status = "ok"
        except (ArithmeticError, np.linalg.LinAlgError, RuntimeError, ValueError) as exc:
            p, status, extra = None, type(exc).__name__, [None] * (2 + len(LOSSES))
        wall, cpu = perf_counter() - start, process_time() - cpu
    rss = peak_rss_mib()
    fixed = [float(_gcm_krr(*data, None, None, ridge=value)) for value in PENALTIES]
    check(data_digest(*data) == h and all(0 <= q <= 1 for q in fixed), "invalid fixed-fit check")
    return (d, case, rep, h, fold_seed(rep), status, p, wall, cpu, rss, len(notices), *extra, *fixed)


def metadata(task, checksum, code):
    return dict(mode="gcm-cv", task=list(task), sha256=checksum, source=code, **prior.grid.PLAN["versions"])


def execute(raw, index):
    check(len(os.sched_getaffinity(0)) == 1 and all(i["num_threads"] == 1 for i in threadpool_info()),
          "one CPU and one numerical thread required")
    env = prior.grid.PLAN["versions"]
    check(platform.python_version() == env["python"] and all(version(k) == v for k, v in env["packages"].items()),
          "different environment")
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
