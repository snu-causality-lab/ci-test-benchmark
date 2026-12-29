"""Run the six additional graph configurations with paired query seeds."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np
from threadpoolctl import threadpool_info

from ci_benchmark.methods import _gcm_krr, run_port
from ci_benchmark.runner import seed_for
from extension import graph_nulls as prior, common_hsic as hsic
from extension.graph_nulls import base, ng
from extension.summarize_networks import digest, require

DESIGN = base.ROOT/"docs/graph-settings-plan.md"
MEDIAN = "kci_causal_learn_median"
SMALL = "gcm_krr_0.0001"
CONFIGS = (MEDIAN, SMALL, "rcit_25", "rcit_100", "rcot_25", "rcot_100")
PAIRS = [(MEDIAN, "kci_causal_learn"), (SMALL, "gcm_krr"), ("rcit_25", "rcit_100"),
         ("rcot_25", "rcot_100"), (MEDIAN, "gcm_krr")]


def source():
    return sha256((prior.source()+digest(DESIGN)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    tasks = prior.schedule()
    require(prior.PLAN["n"] == 256 and prior.PLAN["omega"] == [.4, .8, 1.6]
            and len(tasks) == 144 and len({t["graph_id"] for t in tasks}) == 48, "changed schedule")
    return tasks


def order(task):
    rng = np.random.default_rng(seed_for("graph-settings", task["graph_id"], task["omega"]))
    return [CONFIGS[i] for i in rng.permutation(len(CONFIGS))]


def thresholds(task):
    return [] if task["omega"] == .8 else [.05, .10]


def adapter(method):
    return method.split("_")[0]+"_causal_learn" if method.startswith(("rcit_", "rcot_")) else method


def evaluate(method, x, y, z, rng):
    require(method in CONFIGS and z.shape[1] > 0, "unknown conditional test")
    if method == MEDIAN:
        return ng.run(method, x, y, z, rng)
    if method == SMALL:
        return _gcm_krr(x, y, z, rng, None, ridge=.0001)
    tag, features = method.split("_")
    return run_port(x, y, z, rng, rcit=tag == "rcit", conditioning_features=int(features))


def fixed(data, gid, q, method):
    a, b, z, common = q
    rng = np.random.default_rng(seed_for(ng.PLAN["seed"], gid, adapter(method), a, b, tuple(z)))
    inputs = data[:, a].copy(), data[:, b].copy(), data[:, z]
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            p = float(evaluate(method, *inputs, rng))
            if not 0 <= p <= 1:
                raise ArithmeticError("p-value out of range")
            status = "ok"
        except (ArithmeticError, ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
            status, p = type(exc).__name__, None
        wall, seconds = perf_counter()-start, process_time()-cpu
    return dict(a=a, b=b, z=z, common=common, status=status, p=p, cpu_s=seconds, wall_s=wall,
                warnings=len(notices), categories=sorted({w.category.__name__ for w in notices}),
                peak_mib=ng.peak_rss_mib())


def search(data, gid, alpha, method):
    def test(name, x, y, z, rng):
        if z.shape[1]:
            require(name == adapter(method), "changed conditional adapter")
            return evaluate(method, x, y, z, rng)
        require(name == hsic.PLAN["marginal"], "changed marginal adapter")
        return ng.run(name, x, y, z, rng)

    return hsic.search(data, adapter(method), gid, alpha, test=test)


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid graph")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists(), "existing result")
    task = tasks[index]
    gid = task["graph_id"]
    arcs, data = base.population(task)
    questions = list(prior.nulls(task, arcs))
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  versions=ng.PINS, python=ng.platform.python_version(), settings=[])
    for method in order(task):
        calls = [fixed(data, gid, q, method) for q in questions]
        searches = [search(data, gid, a, method) for a in thresholds(task)]
        require(ng.data_digest(data) == record["data_sha256"], "changed data")
        record["settings"].append(dict(method=method, calls=calls, searches=searches))
        print(index, method, len(calls), [s["status"] for s in searches], ng.peak_rss_mib(), flush=True)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
