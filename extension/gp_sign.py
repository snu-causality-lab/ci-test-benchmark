"""Add GP-tuned KCI on the same three-covariate nulls."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import signal
from time import perf_counter, process_time
import warnings

import numpy as np

from extension import sign_dimensions as study
from extension.challenge import check, ROOT
from extension.kci_dimension import digest

METHOD = "kci_causal_learn_gp"
PLAN = ROOT / "docs/gp-sign-plan.md"
BLOCK, BUDGET = 8, 60
ERRORS = ("FloatingPointError", "LinAlgError", "OverflowError", "ZeroDivisionError",
          "RuntimeError", "ArithmeticError", "ValueError", "TimeoutError")


def source():
    return sha256((study.source()+digest(PLAN)+digest(Path(__file__))).encode()).hexdigest()


def pairs(index):
    check(0 <= index < 250 and BLOCK*250 == study.PLAN["null_draws"], "invalid index")
    return range(index*BLOCK, (index+1)*BLOCK)


def expire(*_):
    raise TimeoutError("GP fit CPU limit")


def run(raw, index):
    from sklearn.exceptions import ConvergenceWarning
    from importlib.metadata import version

    study.schedule()
    check(len(os.sched_getaffinity(0)) == 1 and platform.python_version() == study.PLAN["python"]
          and all(version(k) == v for k, v in study.PLAN["packages"].items()), "environment mismatch")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "existing result")
    code = source()
    signal.signal(signal.SIGPROF, expire)
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(study.HEADER)
        for rep in pairs(index):
            seed = study.signs.method_seed(METHOD, "null", rep)
            for i in (rep % 2, 1-rep % 2):
                data, full = study.draw(i, rep, 3)
                before = study.data_digest(*data)
                rng = np.random.default_rng(seed)
                np.random.seed(seed % 2**32)
                with warnings.catch_warnings(record=True) as notes:
                    warnings.simplefilter("always")
                    t, c = perf_counter(), process_time()
                    try:
                        signal.setitimer(signal.ITIMER_PROF, BUDGET)
                        p = study.run(METHOD, *data, rng)
                        status = "ok"
                    except Exception as exc:
                        status, p = type(exc).__name__, None
                        if status not in ERRORS:
                            raise
                    finally:
                        signal.setitimer(signal.ITIMER_PROF, 0)
                    wall, cpu = perf_counter()-t, process_time()-c
                check(study.data_digest(*data) == before, "sample mutated")
                writer.writerow((i, METHOD, "null", rep, before, p, status, wall, cpu, study.peak_rss_mib(),
                                 len(notes), sum(issubclass(w.category, ConvergenceWarning) for w in notes),
                                 seed, 3, full))
    path.with_suffix(".partial").rename(path)
    with path.with_suffix(".json").open("x") as f:
        json.dump(dict(index=index, source=code, sha256=digest(path)), f)
    print(index, digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    run(args.raw, args.index)
