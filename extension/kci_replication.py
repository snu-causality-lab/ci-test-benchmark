"""Repeat the five frozen choices on fresh draws after screening the grid."""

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

from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge, kci_dimension as study
from extension.challenge import check
from extension.kci_grid import evaluate

MANIFEST = study.ROOT / "suites/kci-replication.json"
PLAN = json.loads(MANIFEST.read_bytes())


def source():
    return sha256((study.runner_hash("grid") + study.digest(MANIFEST) +
                   study.digest(Path(__file__))).encode()).hexdigest()


def schedule():
    check(study.digest(study.MANIFEST) == PLAN["grid_sha256"], "different study")
    check(study.digest(challenge.MANIFEST) == study.PLAN["challenge_sha256"], "different challenge")
    check(PLAN["seed"] not in {study.PLAN["seed"], challenge.PLAN["seed"]}, "must use fresh draws")
    check(set(PLAN["methods"]) <= set(study.PLAN["methods"]), "unknown setting")
    check(all(k % PLAN["block"] == 0 for k in PLAN["counts"].values()), "incomplete block")
    return [(case, split, start) for case in PLAN["cases"] for split, total in PLAN["counts"].items()
            for start in range(0, total, PLAN["block"])]


def block(task):
    from sklearn.exceptions import ConvergenceWarning
    i, split, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        x, y, z, _ = challenge.draw(challenge.PLAN["cases"][i], split, rep, seed=PLAN["seed"])
        h = data_digest(x, y, z)
        seed = seed_for(PLAN["seed"], i, split, rep)
        np.random.seed(seed % 2**32)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            t, c = perf_counter(), process_time()
            try:
                p = evaluate(study.PLAN, method, x, y, z, seed)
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
    meta = dict(task=task, mode="replication", source=source(), sha256=study.digest(path),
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
