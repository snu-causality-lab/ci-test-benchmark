"""Fit the registered GP version of KCI on archived common-parent draws."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import signal
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import gp_sign as gp, shared_parent as parent
from extension.summarize_networks import digest, require

MANIFEST = parent.ROOT / "suites/gp-parent.json"
DESIGN = parent.ROOT / "docs/gp-parent-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())


def schedule():
    require(PLAN == dict(base=parent.MANIFEST.name, sha256=digest(parent.MANIFEST), omega=1.6, dz=3,
                         block=25, method=gp.METHOD, cpu_limit_s=gp.BUDGET)
            and parent.PLAN["block"] == 25, "changed GP protocol")
    return parent.schedule()


def source():
    inputs = gp.source()+parent.source()+"".join(map(digest, [MANIFEST, DESIGN, Path(__file__)]))
    return sha256(inputs.encode()).hexdigest()


def seed(split, rep):
    return seed_for("test", "kci", parent.PLAN["seed"], split, rep)


def check_runtime():
    pins = gp.study.PLAN
    require(len(os.sched_getaffinity(0)) == 1 and platform.python_version() == pins["python"]
            and all(version(k) == v for k, v in pins["packages"].items()), "wrong runtime")


def payload(split, start, code):
    return dict(split=split, start=start, source=code, manifest=digest(MANIFEST),
                python=gp.study.PLAN["python"], versions=gp.study.PLAN["packages"], datasets=[])


def trial(split, rep):
    from sklearn.exceptions import ConvergenceWarning
    w, d = PLAN["omega"], PLAN["dz"]
    data = parent.draw(split, rep, w, d)
    before = data_digest(*data)
    for a in data:
        a.setflags(write=False)
    key = seed(split, rep)
    rng = np.random.default_rng(key)
    np.random.seed(key % 2**32)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        previous = signal.signal(signal.SIGPROF, gp.expire)
        t, c = perf_counter(), process_time()
        try:
            signal.setitimer(signal.ITIMER_PROF, PLAN["cpu_limit_s"])
            p = float(gp.study.run(gp.METHOD, *data, rng))
            status = "ok"
        except Exception as exc:
            status, p = type(exc).__name__, None
            if status not in gp.ERRORS:
                raise
        finally:
            signal.setitimer(signal.ITIMER_PROF, 0)
            signal.signal(signal.SIGPROF, previous)
        wall, cpu = perf_counter()-t, process_time()-c
    require(data_digest(*data) == before, "mutated sample")
    row = dict(method="kci", setting="gp", seed=key, status=status, p=p, wall_s=wall, cpu_s=cpu,
               rss_mib=peak_rss_mib(), warnings=len(notices),
               warning_counts=Counter(n.category.__name__ for n in notices),
               convergence=sum(issubclass(n.category, ConvergenceWarning) for n in notices))
    return dict(rep=rep, omega=w, dz=d, data_sha256=before, calls=[row])


def run(raw, index):
    check_runtime()
    jobs = schedule()
    require(0 <= index < len(jobs), "invalid index")
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.json"
    require(not path.exists(), "existing result")
    split, start = jobs[index]
    result = payload(split, start, source())
    result["datasets"] = [trial(split, rep) for rep in range(start, start+PLAN["block"])]
    with path.open("x") as f:
        json.dump(result, f, separators=(",", ":"), allow_nan=False)
    print(index, split, start, peak_rss_mib())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
