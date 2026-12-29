"""Run four fixed methods on paired linear draws from the KCI sign controls."""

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
from extension import kci_controls as controls
from extension.challenge import check
from extension.kci_dimension import FIELDS, ROOT, digest


MANIFEST = ROOT / "suites/sign-extension.json"
PRIOR = ROOT / "results/kci-controls/controls.json"
PLAN = json.loads(MANIFEST.read_bytes())
HEADER = (*FIELDS, "method_seed")


def source():
    files = (MANIFEST, PRIOR, Path(__file__), ROOT / "docs/sign-extension-plan.md")
    return sha256((controls.source() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    check(digest(controls.MANIFEST) == PLAN["controls_manifest_sha256"]
          and digest(PRIOR) == PLAN["controls_receipt_sha256"], "changed sign controls")
    check(controls.source() == json.loads(PRIOR.read_bytes())["source"], "changed control generator")
    check(PLAN["cases"] == controls.PLAN["cases"][:2]
          and all(PLAN[k] == controls.PLAN[k] for k in ("seed", "n", "dz", "counts", "block", "alpha", "bootstrap")),
          "paired design changed")
    return [(split, start) for split, count in PLAN["counts"].items() for start in range(0, count, PLAN["block"])]


def method_seed(method, split, rep):
    return seed_for(PLAN["seed"], method, "linear", PLAN["n"], split, rep)


def worker(task):
    from sklearn.exceptions import ConvergenceWarning
    split, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        seed = method_seed(method, split, rep)
        # Alternate which sign goes first to balance warm-up effects.
        for i in (rep % 2, 1 - rep % 2):
            x, y, z = controls.draw(i, split, rep)
            before = data_digest(x, y, z)
            rng = np.random.default_rng(seed)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    p = run(method, x, y, z, rng)
                    if not 0 <= p <= 1:
                        raise FloatingPointError("invalid p-value")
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
    order = np.random.default_rng(seed_for(PLAN["seed"], index)).permutation(PLAN["methods"])
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(worker, [(*task, str(m)) for m in order], chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(task=task, mode="sign-extension", source=source(), sha256=digest(path),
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
