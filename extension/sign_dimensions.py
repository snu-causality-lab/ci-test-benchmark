"""Measure paired null rejection for nested subsets of the original sign controls."""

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
from extension import kci_controls as controls, sign_extension as signs
from extension.challenge import ROOT, check
from extension.kci_dimension import digest


MANIFEST = ROOT / "suites/sign-dimensions.json"
PLAN = json.loads(MANIFEST.read_bytes())
HEADER = (*signs.HEADER, "dz", "original_sha256")


def source():
    paths = (MANIFEST, ROOT / "docs/sign-dimensions-plan.md", Path(__file__))
    return sha256((signs.source() + "".join(map(digest, paths))).encode()).hexdigest()


def schedule():
    signs.schedule()
    check(digest(signs.MANIFEST) == PLAN["sign_manifest_sha256"], "changed sign study")
    for name, pin in PLAN["prior_tables"].items():
        check(digest(ROOT / "results" / name) == pin, f"changed prior table {name}")
    check(all(PLAN[k] == signs.PLAN[k] for k in ("seed", "n", "cases", "alpha", "bootstrap", "block"))
          and PLAN["null_draws"] == signs.PLAN["counts"]["null"] == 2000
          and PLAN["prior_dz"] == signs.PLAN["dz"] == 100, "changed paired design")
    check(PLAN["dimensions"] == [2, 3, 20, 50] and PLAN["null_draws"] % PLAN["block"] == 0, "bad grid")
    check(set(PLAN["methods"]) == {*signs.PLAN["methods"], "balanced_wide_1_gamma",
                                   "fisher_all", "cl_median_xy"} and len(PLAN["methods"]) == 7,
          "changed configurations")
    return [(d, start) for d in PLAN["dimensions"] for start in range(0, PLAN["null_draws"], PLAN["block"])]


def draw(i, rep, d):
    check(d in PLAN["dimensions"] and i in (0, 1) and 0 <= rep < PLAN["null_draws"], "bad coordinate")
    x, y, z = controls.draw(i, "null", rep)
    check(z.shape == (PLAN["n"], PLAN["prior_dz"]), "unexpected original data")
    return (x, y, z[:, :d].copy()), data_digest(x, y, z)


def worker(task):
    from sklearn.exceptions import ConvergenceWarning
    d, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        seed = signs.method_seed(method, "null", rep)
        for i in (rep % 2, 1 - rep % 2):
            data, original = draw(i, rep, d)
            before = data_digest(*data)
            rng = np.random.default_rng(seed)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    if method in signs.PLAN["methods"]:
                        p = run(method, *data, rng)
                    else:
                        p = controls.evaluate(method, *data, seed)
                    if not 0 <= p <= 1:
                        raise FloatingPointError("invalid p-value")
                    status = "ok"
                except (ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError) as exc:
                    status, p = type(exc).__name__, None
                wall, cpu = perf_counter() - t, process_time() - c
            check(before == data_digest(*data), "mutated data")
            rows.append((i, method, "null", rep, before, p, status, wall, cpu, peak_rss_mib(), len(notices),
                         sum(issubclass(w.category, ConvergenceWarning) for w in notices), seed, d, original))
    return rows


def metadata(task, checksum, code):
    return dict(mode="sign-dimensions", task=list(task), sha256=checksum, source=code,
                python=PLAN["python"], packages=PLAN["packages"])


def execute(raw, index):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT
    check(callable(KCI_CInd) and callable(RCIT) and len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    check(platform.python_version() == PLAN["python"] and all(version(k) == pin for k, pin in PLAN["packages"].items()),
          "wrong environment")
    tasks = schedule()
    check(0 <= index < len(tasks), "unknown task")
    task = tasks[index]
    code = source()
    order = np.random.default_rng(seed_for(PLAN["seed"], "sign-dimensions", index)).permutation(PLAN["methods"])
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
    report = metadata(task, digest(path), code)
    with path.with_suffix(".json").open("x") as stream:
        json.dump(report, stream)
    print(index, task, report["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
