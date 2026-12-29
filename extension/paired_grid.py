"""Run the equal-budget candidate lists on the paired linear nulls."""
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
from extension import equal_tuning as grid, sign_defaults as draws
from extension.challenge import check, ROOT
from extension.kci_dimension import digest

MANIFEST = ROOT / "suites/paired-grid.json"
CHOICES = ROOT / "results/equal-tuning/selection.csv"
PLAN = json.loads(MANIFEST.read_bytes())
SEEDS = {"kci": "kci_causal_learn", "gcm_krr": "gcm_krr", "rcot": "rcot_causal_learn"}


def source():
    files = (Path(__file__), MANIFEST, CHOICES, ROOT / "docs/paired-grid-plan.md")
    return sha256((draws.source() + grid.runner_hash() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    draws.schedule()
    grid.schedule()
    check(digest(grid.MANIFEST) == PLAN["grid_manifest"] and digest(CHOICES) == PLAN["selection"]
          and digest(draws.prior.MANIFEST) == PLAN["paired_source"], "changed grid, choices or paired inputs")
    check(PLAN["dimensions"] == [20, 50, 100] and PLAN["methods"] == grid.PLAN["methods"]
          and all(PLAN[k] == draws.PLAN[k] for k in ("cases", "n", "seed", "alpha", "bootstrap", "null_draws", "block")),
          "different study")
    return [(d, start) for d in PLAN["dimensions"] for start in range(0, PLAN["null_draws"], PLAN["block"])]


def evaluate(group, value, data, seed):
    rng = np.random.default_rng(seed)
    if group == "rcot":
        return grid.run_port(*data, rng, rcit=False, conditioning_features=value)
    if group == "gcm_krr":
        return grid._gcm_krr(*data, rng, None, ridge=value)
    check(group == "kci", "unknown configuration")
    return grid.sensitivity.evaluate(group, value, data, (seed,))


def worker(task):
    d, start, method = task
    group, value = grid.SETTINGS[method]
    rows = []
    for r in range(start, start + PLAN["block"]):
        seed = draws.prior.signs.method_seed(SEEDS[group], "null", r)
        for i in (r % 2, 1 - r % 2):
            data, original = draws.draw(i, r, d)
            before = data_digest(*data)
            np.random.seed(seed % 2**32)
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t, c = perf_counter(), process_time()
                try:
                    p = float(evaluate(group, value, data, seed))
                    if not 0 <= p <= 1:
                        raise FloatingPointError("invalid p-value")
                    status = "ok"
                except (ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError) as exc:
                    p, status = None, type(exc).__name__
                wall, cpu = perf_counter() - t, process_time() - c
            check(before == data_digest(*data), "input mutation")
            rows.append((i, method, "null", r, before, p, status, wall, cpu, peak_rss_mib(), len(notices),
                         sum(w.category.__name__ == "ConvergenceWarning" for w in notices), seed, d, original))
    return rows


def metadata(task, checksum, code):
    return dict(mode="paired-grid", task=list(task), sha256=checksum, source=code, **grid.PLAN["versions"])


def execute(raw, index):
    from causallearn.utils.RCIT.RCIT import RCIT
    from threadpoolctl import threadpool_info

    check(callable(RCIT) and len(os.sched_getaffinity(0)) == 1
          and all(p["num_threads"] == 1 for p in threadpool_info()), "one CPU and thread required")
    env = grid.PLAN["versions"]
    check(platform.python_version() == env["python"] and all(version(k) == v for k, v in env["packages"].items()),
          "wrong environment")
    tasks = schedule()
    check(0 <= index < len(tasks), "invalid block")
    task = tasks[index]
    code = source()
    order = np.random.default_rng(seed_for(PLAN["seed"], "paired-grid", index)).permutation(PLAN["methods"])
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "existing shard")
    with path.with_suffix(".partial").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(draws.HEADER)
        with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
            for rows in pool.imap(worker, [(*task, str(m)) for m in order], chunksize=1):
                writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    with path.with_suffix(".json").open("x") as f:
        json.dump(metadata(task, digest(path), code), f)
    print(index, task)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    execute(**vars(parser.parse_args()))
