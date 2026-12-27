"""Compare four tuning settings per CI method and benchmark independent query throughput."""

import argparse
from functools import partial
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

from ci_benchmark import dgps
from ci_benchmark.flexible_crt import fit_local_kde
from ci_benchmark.methods import _crt, run
from ci_benchmark.runner import data_digest, draw, peak_rss_mib, seed_for, variants
from extension import sensitivity


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/budget-scale.json"
PLAN = json.loads(MANIFEST.read_bytes())
SCALE = PLAN["scale"]


def check(test, message):
    if not test:
        raise ValueError(message)


def sources():
    files = [MANIFEST, Path(__file__).resolve(), Path(sensitivity.__file__).resolve(),
             sensitivity.MANIFEST, ROOT / "extension/one_cpu.py", *sorted((ROOT / "ci_benchmark").glob("*.py"))]
    return {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest() for path in files}


def tasks():
    block = PLAN["block"]
    check(all(total % block == 0 for total in PLAN["replicates"].values()), "incomplete block")
    cases = PLAN["development"] + PLAN["evaluation"]
    check(len(cases) == len({s["family"] for s in cases}), "repeated mechanism")
    return [(case, split, alt, strength, start)
            for case in cases for split, alt, strength in variants(case)
            for start in range(0, PLAN["replicates"][split], block)]


def scale_tasks():
    return [(n, method) for n in SCALE["n"] for method in SCALE["methods"]]


def dataset(case, split, alt, strength, rep):
    keys = (PLAN["seed"], "grid", case["family"], split, alt, rep)
    spec = dict(n=PLAN["n"], family=case["family"], dz=case["dz"], alternative=alt, strength=strength)
    seed = seed_for("data", *keys)
    if case["family"] == "post_nonlinear" and alt == "sign_flip":
        # The historical post-nonlinear registry accepts constant correlation
        # only. Keep its exact margins and use the shared sign-flip recipe here.
        check(split == "alternative" and 0 < strength < 1, "invalid post-nonlinear alternative")
        rng = np.random.default_rng(seed)
        family, n, d = spec["family"], spec["n"], spec["dz"]
        z = dgps._conditioning_variables(family, n, d, rng)
        mx, my, sx, sy = dgps._parameters(family, z, d)
        u, v = rng.standard_normal((2, n))
        rho = strength * np.where(z[:, 0] < 0, -1., 1.)
        error = rho * u + np.sqrt(1 - strength**2) * v
        data = dgps._observe(family, mx + sx*u, "x"), dgps._observe(family, my + sy*error, "y"), z
    else:
        data = draw(spec, seed, False, split != "alternative")[:3]
    return data, keys


def grid_value(method, setting, data, keys):
    if method == "crt_local_kde":
        rng = np.random.default_rng(seed_for("test", method, *keys))
        return _crt(*data, rng, None, fit_sampler=partial(fit_local_kde, k_exponent=setting))
    return sensitivity.evaluate(method, setting, data, keys)


def measure(f, *args):
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            p = float(f(*args))
            check(0 <= p <= 1., "invalid p-value")
            row = dict(status="ok", p=p)
        except Exception as exc:
            row = dict(status="error", error=type(exc).__name__, detail=str(exc)[:240])
        row.update(wall_s=perf_counter() - start, cpu_s=process_time() - cpu,
                   warnings=sorted({w.category.__name__ for w in notices}))
        return row


def grid_block(task):
    check(len(os.sched_getaffinity(0)) == 1, "bind to one CPU")
    # Exclude first imports from the development CPU budget.
    from causallearn.utils.KCI.KCI import KCI_CInd  # noqa: F401
    from causallearn.utils.RCIT.RCIT import RCIT  # noqa: F401

    case, split, alt, strength, start = task
    grid = [(method, value) for method, values in PLAN["grid"].items() for value in values]
    rows = []
    for rep in range(start, start + PLAN["block"]):
        data, keys = dataset(case, split, alt, strength, rep)
        digest = data_digest(*data)
        for a in data:
            a.setflags(write=False)
        order = np.random.default_rng(seed_for("order", *keys)).permutation(len(grid))
        results = []
        for i in order:
            method, setting = grid[i]
            results.append(dict(method=method, setting=setting, **measure(grid_value, method, setting, data, keys)))
        check(digest == data_digest(*data), "input mutation")
        rows.append(dict(rep=rep, data_sha256=digest, results=results))
    return dict(rows=rows, worker_peak_mib=peak_rss_mib())


def scale_input(n, repeat, rep):
    alt = rep >= SCALE["calls"] // 2
    keys = (PLAN["seed"], "scale", n, repeat, rep)
    spec = dict(n=n, family=SCALE["family"], dz=SCALE["dz"], alternative="correlation" if alt else "null",
                strength=SCALE["strength"] if alt else 0.)
    data = draw(spec, seed_for("data", *keys), False, not alt)[:3]
    for a in data:
        a.setflags(write=False)
    return data, keys


def distinct_cores(allowed):
    physical = {}
    for cpu in sorted(allowed):
        topology = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        pair = tuple(int((topology / f).read_text()) for f in ("physical_package_id", "core_id"))
        physical.setdefault(pair, cpu)
    return list(physical.values())


def scale_value(method, data, keys):
    return run(method, *data, np.random.default_rng(seed_for("test", method, *keys)))


def scale_worker(conn, cpu, method, jobs, warm):
    os.sched_setaffinity(0, {cpu})
    check(os.sched_getaffinity(0) == {cpu}, "CPU binding failed")
    scale_value(method, *warm)
    conn.send("ready")
    check(conn.recv() == "go", "invalid worker command")
    rows = [dict(rep=rep, **measure(scale_value, method, *args)) for rep, args in jobs]
    conn.send(dict(cpu=cpu, peak_mib=peak_rss_mib(), rows=rows))
    conn.close()


def scale_batch(method, inputs, warm, cpus):
    """Fork read-only data, wait for all warmups, then time dispatch through collection."""
    ctx = mp.get_context("fork")
    active = []
    try:
        for i, cpu in enumerate(cpus):
            jobs = [(j, inputs[j]) for j in range(i, len(inputs), len(cpus))]
            conn, child = ctx.Pipe()
            worker = ctx.Process(target=scale_worker, args=(child, cpu, method, jobs, warm))
            worker.start()
            child.close()
            active.append((worker, conn))
        for _, conn in active:
            check(conn.recv() == "ready", "worker failed to warm up")
        start = perf_counter()
        for _, conn in active:
            conn.send("go")
        workers = [conn.recv() for _, conn in active]
        elapsed = perf_counter() - start
        for worker, _ in active:
            worker.join()
            check(worker.exitcode == 0, "worker failed")
        return dict(workers=workers, wall_s=elapsed)
    finally:
        for worker, conn in active:
            conn.close()
            if worker.is_alive():
                worker.terminate()
                worker.join()


def scale_block(task):
    n, method = task
    cpus = distinct_cores(os.sched_getaffinity(0))
    counts = SCALE["workers"]
    check(len(cpus) >= max(counts), "request four physical cores")
    rows = []
    for repeat in range(SCALE["repeats"]):
        inputs = [scale_input(n, repeat, rep) for rep in range(SCALE["calls"])]
        warm = scale_input(n, repeat, -1)
        hashes = [data_digest(*data) for data, _ in inputs]
        start = repeat % len(counts)
        for count in counts[start:] + counts[:start]:
            batch = scale_batch(method, inputs, warm, cpus[:count])
            rows.append(dict(repeat=repeat, count=count, data_sha256=hashes, **batch))
    return dict(rows=rows)


def run_task(mode, directory, index):
    from threadpoolctl import threadpool_limits

    schedule, action = (tasks, grid_block) if mode == "grid" else (scale_tasks, scale_block)
    check(0 <= index < len(schedule()), "invalid task number")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{index:04d}.json"
    check(not target.exists(), "output already exists")
    versions = {p: version(p) for p in ("numpy", "scipy", "causal-learn", "momentchi2", "scikit-learn")}
    check(versions["causal-learn"] == "0.1.4.8" and versions["momentchi2"] == "0.1.8"
          and versions["numpy"] == "1.26.4", "incompatible backend")
    task = schedule()[index]
    with threadpool_limits(limits=1):
        result = action(task)
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    record = dict(index=index, task=task, mode=mode, host=platform.node(), processor=cpu,
                  python=platform.python_version(), versions=versions, source=sources(), **result)
    pending = target.with_suffix(".partial")
    with pending.open("x") as stream:
        json.dump(record, stream, allow_nan=False)
    pending.rename(target)
    print(mode, index, len(result["rows"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for mode in ("grid", "scale"):
        sub = commands.add_parser(mode)
        sub.add_argument("directory", type=Path)
        sub.add_argument("index", type=int)
    sub = commands.add_parser("summarize")
    for field in ("grid", "scale", "destination"):
        sub.add_argument(field, type=Path)
    args = parser.parse_args()
    if args.mode == "summarize":
        from extension.budget_scale_summary import summarize
        summarize(args.grid, args.scale, args.destination)
    else:
        run_task(args.mode, args.directory, args.index)
