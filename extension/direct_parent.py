"""Pair direct effects with archived correlated-innovation alternatives."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import signal
from time import perf_counter, process_time
import warnings

import numpy as np

from extension import gp_parent as gp
from extension.gp_parent import parent, data_digest, peak_rss_mib, seed_for
from extension.summarize_networks import digest, require

DESIGN = parent.ROOT/"docs/direct-parent-plan.md"
METHODS = [*parent.SETTINGS, ("kci", "gp")]
EFFECTS = {"positive": .55, "negative": -.55}
BLOCK = 10


def source():
    return sha256((gp.source()+digest(DESIGN)+digest(Path(__file__))).encode()).hexdigest()


def schedule():
    gp.schedule()
    require(len(set(METHODS)) == len(METHODS) == 24
            and parent.ng.PLAN["edge_weight_range"][0] == .55
            and all(parent.PLAN["counts"][s] == 500 for s in EFFECTS), "unexpected comparison")
    return [(s, start) for s in EFFECTS for start in range(0, 500, BLOCK)]


def order(split, rep):
    rng = np.random.default_rng(seed_for(parent.PLAN["seed"], "order", split, rep, 1.6, 3))
    return [METHODS[i] for i in rng.permutation(len(METHODS))]


def g(t):
    return np.sin(1.6*t) + .7*(np.cos(t)-np.exp(-.5))


def draw(split, rep):
    rng = np.random.default_rng(seed_for(parent.PLAN["seed"], "data", split, rep))
    a, b, c, u, v = rng.standard_normal((5, 256))
    mu = .85*g(a)
    x = mu+u
    return x, mu+EFFECTS[split]*g(x)+v, np.column_stack((a, b, c))


def trial(key, data, split, rep):
    is_gp = key == ("kci", "gp")
    if is_gp:
        seed = gp.seed(split, rep)
        rng = np.random.default_rng(seed)
        np.random.seed(seed % 2**32)
        previous = signal.signal(signal.SIGPROF, gp.gp.expire)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            if is_gp:
                signal.setitimer(signal.ITIMER_PROF, gp.gp.BUDGET)
                p = float(gp.gp.study.run(gp.gp.METHOD, *data, rng))
            else:
                p = float(parent.evaluate(*key, data, split, rep))
            if not 0 <= p <= 1:
                raise ArithmeticError("invalid p-value")
            status = "ok"
        except Exception as exc:
            p, status = None, type(exc).__name__
            if status not in gp.gp.ERRORS:
                raise
        finally:
            if is_gp:
                signal.setitimer(signal.ITIMER_PROF, 0)
                signal.signal(signal.SIGPROF, previous)
        wall, seconds = perf_counter()-start, process_time()-cpu
    return dict(method=key[0], setting=key[1], status=status, p=p, wall_s=wall, cpu_s=seconds,
                rss_mib=peak_rss_mib(), warnings=len(notices),
                warning_counts=Counter(w.category.__name__ for w in notices))


def run(raw, index):
    gp.check_runtime()
    jobs = schedule()
    require(0 <= index < len(jobs), "unknown block")
    from causallearn.utils.KCI.KCI import KCI_CInd  # noqa: F401
    from causallearn.utils.RCIT.RCIT import RCIT  # noqa: F401

    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json"
    require(not path.exists(), "existing result")
    split, start = jobs[index]
    record = dict(split=split, start=start, source=source(), versions=gp.gp.study.PLAN["packages"], datasets=[])
    for rep in range(start, start+BLOCK):
        data = draw(split, rep)
        fingerprint = data_digest(*data)
        for col in data:
            col.setflags(write=False)
        calls = [trial(key, data, split, rep) for key in order(split, rep)]
        require(data_digest(*data) == fingerprint, "modified input")
        record["datasets"].append(dict(rep=rep, data_sha256=fingerprint, calls=calls))
        print(index, rep, sum(r["status"] != "ok" for r in calls), flush=True)
    with path.open("x") as f:
        json.dump(record, f, separators=(",", ":"), allow_nan=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
