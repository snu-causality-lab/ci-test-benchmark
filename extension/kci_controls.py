"""Paired reinforcement and cancellation with the five frozen KCI configurations."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.methods import _fisher_z
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge, kci_dimension as study, kci_grid, kci_replication as replica
from extension.challenge import check

MANIFEST = study.ROOT / "suites/kci-controls.json"
PLAN = json.loads(MANIFEST.read_bytes())
COLUMNS = {"fisher_none": 0, "fisher_active": 2, "fisher_all": PLAN["dz"]}


def source():
    return sha256((replica.source() + study.digest(MANIFEST) + study.digest(Path(__file__))).encode()).hexdigest()


def schedule():
    replica.schedule()
    check(study.digest(replica.MANIFEST) == PLAN["replication_sha256"], "replication changed")
    check(PLAN["cases"] == ["cancellation", "reinforcement", "curved"], "unexpected design order")
    check(PLAN["methods"] == replica.PLAN["methods"] + list(COLUMNS), "different methods")
    check(PLAN["seed"] not in {p["seed"] for p in (replica.PLAN, study.PLAN, challenge.PLAN)}, "use fresh data")
    check(all(PLAN[k] == replica.PLAN[k] for k in ("counts", "band", "alpha", "block")), "changed protocol")
    return [(i, split, start) for i in range(len(PLAN["cases"])) for split, n in PLAN["counts"].items()
            for start in range(0, n, PLAN["block"])]


def draw(i, split, rep):
    design, n, d = PLAN["cases"][i], PLAN["n"], PLAN["dz"]
    if design != "reinforcement":
        family = "linear" if design == "cancellation" else "curved"
        return challenge.draw((family, n, d), split, rep, seed=PLAN["seed"])[:3]
    # Reuse the original linear innovation and covariate streams, changing only mY.
    key = PLAN["seed"], "linear", n, split, rep
    e, f = np.random.default_rng(seed_for("innovations", *key)).normal(size=(2, n))
    z = np.random.default_rng(seed_for("covariates", *key)).normal(size=(d, n)).T.copy()
    a, b = z[:, :2].T
    rho = {"null": 0., "local_3": 3 / np.sqrt(n)}[split]
    v = rho * e + np.sqrt(1 - rho**2) * f
    return .6 * a - .3 * b + e, .3 * a - .5 * b + v, z


def evaluate(method, x, y, z, seed):
    if method in COLUMNS:
        return _fisher_z(x, y, z[:, :COLUMNS[method]], None, None)
    return kci_grid.evaluate(study.PLAN, method, x, y, z, seed)


def block(task):
    from sklearn.exceptions import ConvergenceWarning
    i, split, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        x, y, z = draw(i, split, rep)
        h = data_digest(x, y, z)
        seed = seed_for(PLAN["seed"], i, split, rep)
        np.random.seed(seed % 2**32)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            t, c = perf_counter(), process_time()
            try:
                p = evaluate(method, x, y, z, seed)
                if not 0 <= p <= 1:
                    raise FloatingPointError("invalid p")
                status = "ok"
            except (ArithmeticError, np.linalg.LinAlgError) as exc:
                status, p = type(exc).__name__, None
            wall, cpu = perf_counter() - t, process_time() - c
        check(h == data_digest(x, y, z), "mutation")
        rows.append((i, method, split, rep, h, p, status, wall, cpu, peak_rss_mib(), len(notices),
                     sum(issubclass(w.category, ConvergenceWarning) for w in notices)))
    return rows


def execute(raw, index):
    from causallearn.utils.KCI.KCI import KCI_CInd
    check(callable(KCI_CInd) and len(os.sched_getaffinity(0)) == 1, "one CPU and KCI required")
    packages = {k: version(k) for k in ("numpy", "scipy", "scikit-learn", "causal-learn")}
    check("causal-learn==" + packages["causal-learn"] == study.PLAN["backend"], "wrong port")
    tasks = schedule()
    check(0 <= index < len(tasks), "bad index")
    task = tasks[index]
    order = np.random.default_rng(seed_for(PLAN["seed"], index)).permutation(PLAN["methods"])
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(study.FIELDS)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(block, [(*task, str(m)) for m in order], chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(task=task, mode="controls", source=source(), sha256=study.digest(path),
                python=platform.python_version(), packages=packages, host=platform.node())
    with path.with_suffix(".json").open("x") as f:
        json.dump(meta, f)
    print(index, task, meta["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    a = parser.parse_args()
    execute(a.raw, a.index)
