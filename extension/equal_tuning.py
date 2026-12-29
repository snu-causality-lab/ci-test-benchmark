"""Replay three four-setting grids on the same challenge and development samples."""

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

from ci_benchmark.methods import _gcm_krr, run_port
from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge, kci_dimension, sensitivity
from extension.challenge import check
from extension.kci_dimension import FIELDS, ROOT, dataset, digest


MANIFEST = ROOT / "suites/equal-tuning.json"
PLAN = json.loads(MANIFEST.read_bytes())
BUDGET = ROOT / "suites/budget-scale.json"
SETTINGS = {name: (method, value) for method, names in PLAN["groups"].items()
            for name, value in zip(names, PLAN["grid"][method], strict=True)}


def runner_hash():
    paths = (Path(__file__), MANIFEST, BUDGET, ROOT / "docs/equal-tuning-plan.md")
    return sha256((kci_dimension.runner_hash("grid") + "".join(map(digest, paths))).encode()).hexdigest()


def schedule():
    check(digest(challenge.MANIFEST) == PLAN["challenge_sha256"]
          and digest(kci_dimension.MANIFEST) == PLAN["dimension_sha256"]
          and digest(BUDGET) == PLAN["budget_sha256"], "different input manifest")
    grid = json.loads(BUDGET.read_bytes())["grid"]
    check(all(PLAN[k] == kci_dimension.PLAN[k] for k in ("seed", "cases", "counts", "alpha", "band", "bootstrap")),
          "different dimension study")
    check(PLAN["grid"] == {m: grid[m] for m in ("kci", "rcot", "gcm_krr")}, "different budget grid")
    expected = [f"{'cl' if m == 'kci' else m}_{value}" for m, values in PLAN["grid"].items() for value in values]
    check(list(SETTINGS) == PLAN["methods"] == expected, "incorrect method names or order")
    block = PLAN["block"]
    counts = PLAN["counts"]
    check(block > 0 and all(n % block == 0 for n in counts.values()), "partial block")
    return [(case, split, start) for start in range(0, max(counts.values()), block)
            for split, n in counts.items() if start < n for case in PLAN["cases"]]


def evaluate(case, split, rep, method, data):
    """Preserve the historical seeds for the KCI grid and the RCoT port."""
    family, n, _ = challenge.PLAN["cases"][case]
    group, value = SETTINGS[method]
    if group == "kci":
        seed = seed_for(PLAN["seed"], "spectrum", family, n, split, rep)
        np.random.seed(seed % 2**32)
        return sensitivity.evaluate(group, value, data, (seed,))
    seed = PLAN["seed"] if split.startswith("dev_") else challenge.PLAN["seed"]
    legacy = "rcot_causal_learn" if group == "rcot" else "gcm_krr"
    rng = np.random.default_rng(seed_for(seed, legacy, family, n, split.removeprefix("dev_"), rep))
    if group == "rcot":
        return run_port(*data, rng, rcit=False, conditioning_features=value)
    if group == "gcm_krr":
        return _gcm_krr(*data, rng, None, ridge=value)
    raise ValueError(f"Unknown grid {group}")


def worker(task):
    case, split, start, method = task
    rows = []
    for rep in range(start, start + PLAN["block"]):
        data = dataset(case, split, rep)
        key = data_digest(*data)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            t0, c0 = perf_counter(), process_time()
            try:
                p = float(evaluate(case, split, rep, method, data))
                if not 0 <= p <= 1:
                    raise FloatingPointError("invalid p-value")
                status = "ok"
            except ImportError:
                raise
            except Exception as exc:
                p, status = None, type(exc).__name__
            wall, cpu = perf_counter() - t0, process_time() - c0
        check(key == data_digest(*data), "input mutation")
        rows.append((case, method, split, rep, key, p, status, wall, cpu, peak_rss_mib(), len(notices),
                     sum(w.category.__name__ == "ConvergenceWarning" for w in notices)))
    return rows


def execute(directory, shard):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT
    from threadpoolctl import threadpool_info

    check(callable(KCI_CInd) and callable(RCIT), "missing backend")
    check(len(os.sched_getaffinity(0)) == 1, "bind one CPU")
    check(all(p["num_threads"] == 1 for p in threadpool_info()), "limit numerical libraries to one thread")
    packages = {k: version(k) for k in PLAN["versions"]["packages"]}
    python = platform.python_version()
    check(dict(python=python, packages=packages) == PLAN["versions"], "different study environment")
    jobs = schedule()
    check(0 <= shard < len(jobs), "invalid shard")
    task = jobs[shard]
    source = runner_hash()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{shard:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    order = np.random.default_rng(seed_for(PLAN["seed"], "equal", shard)).permutation(PLAN["methods"])
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(worker, [(*task, str(m)) for m in order], chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    meta = dict(mode="equal", task=task, source=source, sha256=digest(path), packages=packages,
                python=python, host=platform.node())
    with path.with_suffix(".json").open("x") as f:
        json.dump(meta, f)
    print(shard, task, meta["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("shard", type=int)
    args = parser.parse_args()
    execute(args.directory, args.shard)
