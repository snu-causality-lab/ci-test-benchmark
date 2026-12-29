"""Replay continuous challenge draws with both directions of innovation correlation."""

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

from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge
from extension.challenge import check, ROOT
from extension.kci_dimension import FIELDS, digest


MANIFEST = ROOT / "suites/direction.json"
PLAN = json.loads(MANIFEST.read_bytes())
BASE = challenge.PLAN
HEADER = (*FIELDS, "method_seed")


def source():
    paths = (MANIFEST, Path(__file__), ROOT / "extension/kci_dimension.py", ROOT / "docs/direction-plan.md")
    return sha256((challenge.source_id() + "".join(map(digest, paths))).encode()).hexdigest()


def schedule():
    for name, pin in PLAN["input_sha256"].items():
        check(digest(ROOT / name) == pin, f"changed {name}")
    check(PLAN["methods"] == BASE["panels"]["continuous"] + ["kci_causal_learn"], "changed methods")
    check(BASE["evaluation"] == BASE["reference"] == 240 and 240 % PLAN["block"] == 0, "changed counts")
    return [(i, start) for i in PLAN["cases"] for start in range(0, BASE["evaluation"], PLAN["block"])]


def draw(i, split, rep):
    family, n, d = case = BASE["cases"][i]
    if split != "negative_3":
        return challenge.draw(case, split, rep)[:3]
    x, _, z, _ = challenge.draw(case, "local_3", rep)
    rng = np.random.default_rng(seed_for("innovations", BASE["seed"], family, n, "local_3", rep))
    e, f = rng.normal(size=(2, n))
    a, b = z[:, :2].T
    mu = .3 * a + .5 * b if family == "linear" else np.cos(b) + .4 * a * b
    rho = -3 / np.sqrt(n)
    return x, mu + (rho * e + np.sqrt(1 - rho**2) * f), z


def method_seed(i, method, split, rep):
    family, n, _ = BASE["cases"][i]
    split = "local_3" if split == "negative_3" else split
    return seed_for(BASE["seed"], method, family, n, split, rep)


def worker(task):
    from sklearn.exceptions import ConvergenceWarning
    i, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        splits = PLAN["splits"] if rep % 2 == 0 else reversed(PLAN["splits"])
        for split in splits:
            x, y, z = draw(i, split, rep)
            before = data_digest(x, y, z)
            seed = method_seed(i, method, split, rep)
            rng = np.random.default_rng(seed)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    p = run(method, x, y, z, rng)
                    status = "ok"
                except (ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError) as exc:
                    status, p = type(exc).__name__, None
                wall, cpu = perf_counter() - t, process_time() - c
            check(data_digest(x, y, z) == before, "mutated input")
            rows.append((i, method, split, rep, before, p, status, wall, cpu, peak_rss_mib(), len(notices),
                         sum(issubclass(w.category, ConvergenceWarning) for w in notices), seed))
    return rows


def execute(raw, index):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT
    check(callable(KCI_CInd) and callable(RCIT) and len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    packages = {name: version(name) for name in PLAN["packages"]}
    check(packages == PLAN["packages"], f"different environment {packages}")
    packages["scikit-learn"] = version("scikit-learn")
    tasks = schedule()
    check(0 <= index < len(tasks), "index outside schedule")
    task = tasks[index]
    order = np.random.default_rng(seed_for(BASE["seed"], index)).permutation(PLAN["methods"])
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(worker, [(*task, str(m)) for m in order], chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(task=task, mode="direction", source=source(), sha256=digest(path),
                python=platform.python_version(), packages=packages, host=platform.node())
    with path.with_suffix(".json").open("x") as stream:
        json.dump(meta, stream)
    print(index, task, meta["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
