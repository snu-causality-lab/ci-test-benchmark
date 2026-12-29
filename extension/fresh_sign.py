"""Repeat the d=50 conditional null comparison on independent samples and CV folds."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np
from threadpoolctl import threadpool_info

from ci_benchmark.methods import _fisher_z
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import gcm_cv as cv
from extension.challenge import ROOT, check
from extension.kci_dimension import digest


DESIGN = ROOT / "docs/fresh-sign-plan.md"
N, D, PAIRS, BLOCK = 256, 50, 2000, 25
DATA, FOLDS, BOOT = 202612300731, 202612300732, 202612300733
CASES = ("cancellation", "reinforcement")
METHODS = ("gcm_cv", "fisher_z")
ENV = cv.prior.grid.PLAN["versions"]


def source():
    files = (DESIGN, Path(__file__), cv.MANIFEST, Path(cv.__file__), cv.prior.grid.MANIFEST,
             ROOT / "ci_benchmark/methods.py", ROOT / "ci_benchmark/runner.py")
    return sha256("".join(map(digest, files)).encode()).hexdigest()


def schedule():
    check(cv.PENALTIES == [.001, .0001, .01, .1] and cv.PLAN["folds"] == 5
          and cv.PLAN["alpha"] == .05 and cv.PLAN["n"] == N and D in cv.PLAN["dimensions"]
          and tuple(cv.PLAN["cases"]) == CASES and len({DATA, FOLDS, BOOT, cv.PLAN["seed"]}) == 4,
          "unexpected CV design")
    return range(0, PAIRS, BLOCK)


def fold_key(rep):
    # Feed the unchanged CV procedure a fresh key instead of a historical replicate ID.
    return seed_for(FOLDS, "fresh-sign", rep)


def draw(case, rep):
    key = DATA, "linear", N, "null", rep
    z = np.random.default_rng(seed_for("covariates", *key)).normal(size=(D, N)).T.copy()
    u, v = np.random.default_rng(seed_for("innovations", *key)).normal(size=(2, N))
    a, b = z[:, :2].T
    return .6 * a - .3 * b + u, .3 * a + (.5, -.5)[case] * b + v, z


def measure(method, sample, key):
    check(method in METHODS, "unknown method")
    choices, losses = None, None
    with warnings.catch_warnings(record=True) as notes:
        warnings.simplefilter("always")
        t, c = perf_counter(), process_time()
        try:
            if method == "gcm_cv":
                p, chosen, mse = cv.evaluate(*sample, key)
                choices, losses = [cv.PENALTIES[j] for j in chosen], mse.tolist()
            else:
                p = _fisher_z(*sample, None, None)
            if not 0 <= p <= 1:
                raise FloatingPointError("invalid p-value")
            status, p = "ok", float(p)
        except (ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError) as exc:
            status, p, choices, losses = type(exc).__name__, None, None, None
        wall, cpu = perf_counter() - t, process_time() - c
    return dict(method=method, p=p, status=status, choices=choices, losses=losses,
                wall_s=wall, cpu_s=cpu, peak_mib=peak_rss_mib(),
                warnings=Counter(w.category.__name__ for w in notes))


def trial(case, rep):
    sample = draw(case, rep)
    before = data_digest(*sample)
    for array in sample:
        array.setflags(write=False)
    key = fold_key(rep)
    calls = []
    for method in METHODS:
        calls.append(measure(method, sample, key))
        check(data_digest(*sample) == before, "mutated sample")
    return dict(case=case, rep=rep, data_sha256=before, fold_seed=cv.fold_seed(key), calls=calls)


def metadata(index, start, code):
    return dict(index=index, start=start, source=code, n=N, dz=D, **ENV)


def run(raw, index):
    check(len(os.sched_getaffinity(0)) == 1 and all(r["num_threads"] == 1 for r in threadpool_info())
          and platform.python_version() == ENV["python"]
          and all(version(k) == v for k, v in ENV["packages"].items()), "wrong runtime")
    starts = schedule()
    check(0 <= index < len(starts), "invalid block")
    start = starts[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json"
    check(not path.exists(), "existing block")
    record = metadata(index, start, source())
    record["trials"] = [trial(case, r) for r in range(start, start + BLOCK)
                        for case in (r % 2, 1 - r % 2)]
    with path.open("x") as stream:
        json.dump(record, stream, separators=(",", ":"), allow_nan=False)
    print(index, start, digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
