"""Measure the categorical challenge panel on fresh, paired binary nulls."""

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

from ci_benchmark.methods import METHODS, _fisher_z, run
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge
from extension.challenge import ROOT, check


MANIFEST = ROOT / "suites/binary-sign.json"
PLAN = json.loads(MANIFEST.read_bytes())
PACKAGES = ("numpy", "scipy", "scikit-learn", "JPype1")
FAILURES = ("FloatingPointError", "LinAlgError", "OverflowError", "ZeroDivisionError", "RuntimeError",
            "ArithmeticError", "ValueError", "BackendError")
FIELDS = ("rep", "design", "method", "method_seed", "data_sha256", "status", "p", "wall_s", "cpu_s",
          "peak_mib", "warnings", "source_sha256", "python", *PACKAGES)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source():
    files = (MANIFEST, Path(__file__), ROOT / "docs/binary-sign-plan.md")
    return sha256((challenge.source_id() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    check(digest(challenge.MANIFEST) == PLAN["challenge_sha256"], "changed challenge")
    check(challenge.PLAN["cases"][PLAN["challenge_case"]] == ["binary", PLAN["n"], PLAN["dz"]]
          and PLAN["methods"] == challenge.PLAN["panels"]["categorical"] + ["fisher_none"],
          "different categorical configuration")
    check(PLAN["seed"] != challenge.PLAN["seed"] and PLAN["replicates"] % PLAN["block"] == 0,
          "use fresh draws and complete blocks")
    return range(0, PLAN["replicates"], PLAN["block"])


def draw(design, rep):
    check(design in PLAN["cases"], "unknown design")
    case = challenge.PLAN["cases"][PLAN["challenge_case"]]
    x, y, z, types = challenge.draw(case, "null", rep, seed=PLAN["seed"])
    if design == "reinforcement":
        rng = np.random.default_rng(seed_for("innovations", PLAN["seed"], "binary", PLAN["n"], "null", rep))
        _, f = rng.normal(size=(2, PLAN["n"]))
        a, b = 2 * z[:, :2].T - 1
        y = (.3 * a - .5 * b + f > 0).astype(float)
    return x, y, z, types


def method_seed(method, rep):
    return seed_for(PLAN["seed"], method, "binary", PLAN["n"], "null", rep)


def evaluate(method, x, y, z, types, rng):
    if method == "fisher_none":
        return _fisher_z(x, y, z[:, :0], None, None)
    kwargs = {"column_types": types} if METHODS[method].multitype else {}
    return run(method, x, y, z, rng, **kwargs)


def worker(task):
    start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        seed = method_seed(method, rep)
        order = PLAN["cases"] if rep % 2 == 0 else reversed(PLAN["cases"])
        for design in order:
            x, y, z, types = draw(design, rep)
            before = data_digest(x, y, z)
            rng = np.random.default_rng(seed)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    p = evaluate(method, x, y, z, types, rng)
                    if not 0 <= p <= 1:
                        raise FloatingPointError("invalid p-value")
                    status = "ok"
                except ImportError:
                    raise
                except Exception as exc:
                    failure = type(exc).__name__
                    status, p = failure if failure in FAILURES else "BackendError", None
                wall, cpu = perf_counter() - t, process_time() - c
            check(before == data_digest(x, y, z), "method modified its inputs")
            rows.append((rep, design, method, seed, before, status, p, wall, cpu, peak_rss_mib(), len(notices)))
    return rows


def execute(raw, index):
    check(len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    tasks = schedule()
    check(0 <= index < len(tasks), "index outside schedule")
    runtime = (source(), platform.python_version(), *(version(name) for name in PACKAGES))
    check(runtime[-1] == "1.6.0", "install the pinned JPype overlay")
    order = np.random.default_rng(seed_for(PLAN["seed"], index)).permutation(PLAN["methods"])
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        with mp.get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
            for method in order:
                rows = pool.apply(worker, ((tasks[index], str(method)),))
                writer.writerows((*row, *runtime) for row in rows)
    path.with_suffix(".partial").rename(path)
    print(index, digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
