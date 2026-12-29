"""Run the default GFCM and FFCI backends on the original nested paired linear nulls."""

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

from ci_benchmark.ffci_adapter import TETRAD_REVISION, TETRAD_SHA256
from ci_benchmark.gfcm_adapter import GFCM_REVISION
from ci_benchmark.methods import run
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import sign_dimensions as prior
from extension.challenge import ROOT, check
from extension.kci_dimension import digest


MANIFEST = ROOT / "suites/sign-defaults.json"
PLAN = json.loads(MANIFEST.read_bytes())
HEADER = prior.HEADER
FAILURES = {"FloatingPointError", "LinAlgError", "OverflowError", "ZeroDivisionError", "RuntimeError",
            "ArithmeticError", "ValueError", "BackendError"}


def source():
    paths = MANIFEST, ROOT / "docs/sign-defaults-plan.md", Path(__file__)
    return sha256((prior.source() + "".join(map(digest, paths))).encode()).hexdigest()


def schedule():
    prior.schedule()
    receipt = json.loads((ROOT / "results/sign-dimensions/summary.json").read_bytes())
    check(digest(prior.MANIFEST) == PLAN["prior_manifest_sha256"] == receipt["manifest"]
          and receipt["source"] == prior.source() and PLAN["prior_archive_sha256"] == receipt["archive_sha256"],
          "wrong dimension study")
    check(all(PLAN[k] == prior.PLAN[k] for k in ("seed", "n", "cases", "alpha", "null_draws", "block", "bootstrap"))
          and PLAN["dimensions"] == [*prior.PLAN["dimensions"], prior.PLAN["prior_dz"]], "different paired design")
    check(PLAN["methods"] == ["gfcm_author", "ffci_tetrad"] and PLAN["gfcm_revision"] == GFCM_REVISION
          and PLAN["tetrad_revision"] == TETRAD_REVISION and PLAN["tetrad_jar_sha256"] == TETRAD_SHA256,
          "changed methods")
    return [(d, start) for d in PLAN["dimensions"] for start in range(0, PLAN["null_draws"], PLAN["block"])]


def draw(i, rep, d):
    if d != prior.PLAN["prior_dz"]:
        return prior.draw(i, rep, d)
    data = prior.controls.draw(i, "null", rep)
    return data, data_digest(*data)


def worker(task):
    from sklearn.exceptions import ConvergenceWarning
    d, start, method = task
    types = ("continuous",) * (d + 2)
    rows = []
    for rep in range(start, start + PLAN["block"]):
        seed = prior.signs.method_seed(method, "null", rep)
        for i in (rep % 2, 1 - rep % 2):
            data, original = draw(i, rep, d)
            before = data_digest(*data)
            rng = np.random.default_rng(seed)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    p = run(method, *data, rng, column_types=types)
                    status = "ok"
                except (ImportError, MemoryError):
                    raise
                except Exception as exc:
                    failure = type(exc).__name__
                    status, p = failure if failure in FAILURES else "BackendError", None
                wall, cpu = perf_counter() - t, process_time() - c
            check(before == data_digest(*data), "mutated data")
            rows.append((i, method, "null", rep, before, p, status, wall, cpu, peak_rss_mib(), len(notices),
                         sum(issubclass(w.category, ConvergenceWarning) for w in notices), seed, d, original))
    return rows


def metadata(task, checksum, code):
    return dict(mode="sign-defaults", task=list(task), sha256=checksum, source=code,
                python=PLAN["python"], packages=PLAN["packages"])


def execute(raw, index):
    check(len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    check(platform.python_version() == PLAN["python"] and all(version(k) == pin for k, pin in PLAN["packages"].items()),
          "wrong environment")
    tasks = schedule()
    check(0 <= index < len(tasks), "unknown task")
    task = tasks[index]
    code = source()
    order = np.random.default_rng(seed_for(PLAN["seed"], "sign-defaults", index)).permutation(PLAN["methods"])
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        with mp.get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
            for method in order:
                writer.writerows(pool.apply(worker, ((*task, str(method)),)))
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
