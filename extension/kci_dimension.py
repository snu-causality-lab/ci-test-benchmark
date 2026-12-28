"""Generate paired KCI trials on one allocated CPU. The GP pilot uses separate workers."""

import argparse
import csv
from hashlib import sha256
from importlib.metadata import version
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
import signal
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import challenge
from extension.challenge import check

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/kci-dimension.json"
PLAN = json.loads(MANIFEST.read_bytes())
FIELDS = ("case", "method", "split", "rep", "data_sha256", "p", "status",
          "wall_s", "cpu_s", "peak_mib", "warnings", "convergence")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def runner_hash(mode):
    check(mode in ("gp", "grid"), "bad study")
    paths = [Path(__file__), MANIFEST, ROOT / "extension/one_cpu.py"]
    if mode == "grid":
        paths += [ROOT / "extension/kci_grid.py", ROOT / "extension/sensitivity.py",
                  ROOT / "suites/sensitivity.json"]
    return sha256((challenge.source_id() + "".join(map(digest, paths))).encode()).hexdigest()


def schedule(mode):
    spec = PLAN["gp"] if mode == "gp" else PLAN
    check(all(count % spec["block"] == 0 for count in spec["counts"].values()), "partial block")
    return [(case, split, start) for start in range(0, max(spec["counts"].values()), spec["block"])
            for split, count in spec["counts"].items() if start < count for case in PLAN["cases"]]


def dataset(case, split, rep):
    seed = PLAN["seed"] if split.startswith("dev_") else challenge.PLAN["seed"]
    return challenge.draw(challenge.PLAN["cases"][case], split.removeprefix("dev_"), rep, seed=seed)[:3]


def expire(signum, frame):
    raise TimeoutError("GP CPU budget exhausted")


def worker(task):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from sklearn.exceptions import ConvergenceWarning

    case, split, start, method = task
    family, n, _ = challenge.PLAN["cases"][case]
    gp = method == PLAN["gp"]["name"]
    if gp:
        signal.signal(signal.SIGPROF, expire)
    else:
        from extension.kci_grid import evaluate
    count = PLAN["gp"]["block"] if gp else PLAN["block"]
    rows = []
    for rep in range(start, start + count):
        x, y, z = dataset(case, split, rep)
        key = data_digest(x, y, z)
        seed = seed_for(PLAN["seed"], "spectrum", family, n, split, rep)
        np.random.seed(seed % 2**32)
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            t0, c0 = perf_counter(), process_time()
            try:
                if gp:
                    signal.setitimer(signal.ITIMER_PROF, PLAN["gp"]["limit_cpu_s"])
                    try:
                        test = KCI_CInd(est_width="empirical", use_gp=True, approx=True)
                        p = test.compute_pvalue(x[:, None], y[:, None], z)[0]
                    finally:
                        signal.setitimer(signal.ITIMER_PROF, 0)
                else:
                    p = evaluate(PLAN, method, x, y, z, seed)
                if not np.isfinite(p) or not 0 <= p <= 1:
                    raise FloatingPointError("invalid p-value")
                status = "ok"
            except (TimeoutError, ArithmeticError, np.linalg.LinAlgError) as exc:
                p, status = None, type(exc).__name__
            wall, cpu = perf_counter() - t0, process_time() - c0
        check(key == data_digest(x, y, z), "changed sample")
        rows.append((case, method, split, rep, key, p, status, wall, cpu, peak_rss_mib(), len(notices),
                     sum(issubclass(w.category, ConvergenceWarning) for w in notices)))
    return rows


def execute(mode, directory, shard):
    check(len(os.sched_getaffinity(0)) == 1, "allocate and bind one CPU")
    check(digest(challenge.MANIFEST) == PLAN["challenge_sha256"], "changed challenge")
    packages = {name: version(name) for name in ("numpy", "scipy", "scikit-learn", "causal-learn")}
    check("causal-learn==" + packages["causal-learn"] == PLAN["backend"], "wrong backend")
    grid = schedule(mode)
    check(0 <= shard < len(grid), "shard outside schedule")
    task = grid[shard]
    source = runner_hash(mode)
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / f"{shard:04d}.csv"
    check(not path.exists() and not path.with_suffix(".json").exists(), "shard exists")
    with path.with_suffix(".partial").open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(FIELDS)
        if mode == "gp":
            writer.writerows(worker((*task, PLAN["gp"]["name"])))
        else:
            # Import the pinned backend once before isolated single-thread fork workers.
            from causallearn.utils.KCI.KCI import KCI_CInd
            from extension.kci_grid import evaluate
            check(callable(KCI_CInd) and callable(evaluate), "backend unavailable")
            order = np.random.default_rng(seed_for(PLAN["seed"], shard)).permutation(PLAN["methods"])
            with mp.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
                for rows in pool.imap(worker, [(*task, str(method)) for method in order], chunksize=1):
                    writer.writerows(rows)
    path.with_suffix(".partial").rename(path)
    metadata = dict(task=task, mode=mode, source=source, sha256=digest(path), packages=packages,
                    python=platform.python_version(), host=platform.node())
    with path.with_suffix(".json").open("x") as out:
        json.dump(metadata, out)
    print(mode, shard, task, metadata["sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("grid", "gp"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("shard", type=int)
    args = parser.parse_args()
    execute(args.mode, args.directory, args.shard)
