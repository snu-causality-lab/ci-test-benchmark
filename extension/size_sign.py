"""Extend the two linear nulls to 1,024 observations without changing their first 256 rows."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
from time import process_time, perf_counter
import warnings

import numpy as np

from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import paired_grid as prior
from extension.challenge import ROOT, check
from extension.kci_dimension import digest

MANIFEST = ROOT / "suites/size-sign.json"
PLAN = json.loads(MANIFEST.read_bytes())


def source():
    files = (MANIFEST, ROOT / "docs/size-sign-plan.md", Path(__file__))
    return sha256((prior.source() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    record = json.loads((ROOT / "results/paired-grid/summary.json").read_bytes())
    check(prior.source() == record["source"] and record["archive_sha256"] == PLAN["reference_archive"],
          "unexpected reference")
    check(PLAN["pairs"] == prior.PLAN["null_draws"] and PLAN["prefix"] == prior.PLAN["n"]
          and PLAN["n"] == 1024 and PLAN["methods"] == ["gcm_krr_0.001", "gcm_krr_0.01", "rcot_25", "rcot_100"]
          and all(PLAN[k] == prior.PLAN[k] for k in ("alpha", "cases", "block", "dimensions", "bootstrap")),
          "design changed")
    return prior.schedule()


def draw(i, r, d):
    first, _ = prior.draws.draw(i, r, d)
    size = PLAN["n"] - PLAN["prefix"]
    key = PLAN["append_seed"], "linear", size, "null", r
    z = np.random.default_rng(seed_for("covariates", *key)).standard_normal((100, size)).T
    e, f = np.random.default_rng(seed_for("innovations", *key)).standard_normal((2, size))
    a, b = z[:, :2].T
    extra = (.6*a - .3*b + e, .3*a + (.5 if i == 0 else -.5)*b + f, z[:, :d])
    return tuple(np.concatenate(pair) for pair in zip(first, extra)), data_digest(*first)


def worker(task):
    d, start, m = task
    group, value = prior.grid.SETTINGS[m]
    outcomes = []
    for r in range(start, start + PLAN["block"]):
        seed = prior.draws.prior.signs.method_seed(prior.SEEDS[group], "null", r)
        for i in (r % 2, 1 - r % 2):
            data, prefix = draw(i, r, d)
            before = data_digest(*data)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                start_wall, start_cpu = perf_counter(), process_time()
                try:
                    p = float(prior.evaluate(group, value, data, seed))
                    if not 0 <= p <= 1:
                        raise FloatingPointError("invalid probability")
                    status = "ok"
                except (ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError) as exc:
                    p, status = None, type(exc).__name__
                wall, cpu = perf_counter()-start_wall, process_time()-start_cpu
            check(before == data_digest(*data), "input mutation")
            outcomes.append([m, r, i, seed, prefix, before, p, status, wall, cpu, peak_rss_mib(), len(notices),
                             sum(w.category.__name__ == "ConvergenceWarning" for w in notices)])
    return outcomes


def run(raw, index):
    from causallearn.utils.RCIT.RCIT import RCIT
    from threadpoolctl import threadpool_info

    env = prior.grid.PLAN["versions"]
    check(callable(RCIT) and len(os.sched_getaffinity(0)) == 1 and all(t["num_threads"] == 1 for t in threadpool_info())
          and platform.python_version() == env["python"] and all(version(k) == v for k, v in env["packages"].items()),
          "wrong environment")
    tasks = schedule()
    check(0 <= index < len(tasks), "invalid block")
    task = tasks[index]
    record = dict(index=index, task=task, source=source(), versions=env, trials=[])
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.json"
    check(not path.exists(), "output exists")
    order = np.random.default_rng(seed_for(PLAN["append_seed"], index)).permutation(PLAN["methods"])
    with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
        for rows in pool.imap(worker, [(*task, str(m)) for m in order], chunksize=1):
            record["trials"].extend(rows)
    with path.open("x") as f:
        json.dump(record, f, allow_nan=False)
    print(index, task, digest(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
