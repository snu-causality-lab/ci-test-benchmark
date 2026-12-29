"""Run fixed-weight GCM on the shared and direct parent samples."""
import argparse
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark import methods, wgcm
from extension import direct_parent as direct
from extension.direct_parent import data_digest, parent, peak_rss_mib, seed_for
from extension.summarize_networks import digest, require

DESIGN = parent.ROOT / "docs/weighted-parent-plan.md"
METHOD = "wgcm_gam_author"
PINS = {"numpy": "1.26.4", "scipy": "1.12.0", **wgcm.WGCM_DEPENDENCIES}
R_PINS = {"weightedGCM": "0.1.2", "xgboost": "3.4.2.1", "mgcv": "1.9.4"}
BLOCK = 100


def source():
    files = [DESIGN, Path(__file__), Path(methods.__file__), Path(wgcm.__file__)]
    return sha256((direct.source()+"".join(map(digest, files))).encode()).hexdigest()


def schedule():
    direct.schedule()
    return [(mode, split, start) for split, n in parent.PLAN["counts"].items()
            for mode in (("correlation", "direct") if split in direct.EFFECTS else ("null",))
            for start in range(0, n, BLOCK)]


def seed(split, rep):
    return seed_for("test", METHOD, parent.PLAN["seed"], split, rep)


def draw(mode, split, rep):
    if mode == "direct":
        return direct.draw(split, rep)
    return parent.draw(split, rep, 1.6, 3)


def metadata(mode, split, start):
    return dict(source=source(), method=METHOD, mode=mode, split=split, start=start,
                python_packages=PINS, R="4.5.3", r_packages=R_PINS)


def trial(mode, split, rep):
    data = draw(mode, split, rep)
    h = data_digest(*data)
    for col in data:
        col.setflags(write=False)
    key = seed(split, rep)
    rng = np.random.default_rng(key)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        t, c = perf_counter(), process_time()
        try:
            p = float(methods.run(METHOD, *data, rng))
            if not 0 <= p <= 1:
                raise ArithmeticError("invalid p-value")
            status = "ok"
        except (RuntimeError, ArithmeticError, ValueError) as exc:
            status, p = type(exc).__name__, None
        wall, cpu = perf_counter()-t, process_time()-c
    require(h == data_digest(*data), "modified input")
    return dict(rep=rep, seed=key, data_sha256=h, p=p, status=status, cpu_s=cpu,
                wall_s=wall, rss_mib=peak_rss_mib(), warnings=len(notices),
                warning_counts=Counter(w.category.__name__ for w in notices))


def run(raw, index):
    jobs = schedule()
    require(0 <= index < len(jobs), "unknown block")
    require(len(os.sched_getaffinity(0)) == 1 and all(version(k) == v for k, v in PINS.items()),
            "one CPU and pinned Python packages required")
    from rpy2.robjects import r
    from rpy2.robjects.packages import importr

    importr("weightedGCM")
    require(str(r("as.character(getRversion())")[0]) == "4.5.3" and all(
        str(r(f'as.character(packageVersion("{k}"))')[0]) == v for k, v in R_PINS.items()),
        "unexpected R runtime")
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json"
    require(not path.exists(), "existing block")
    mode, split, start = jobs[index]
    record = metadata(mode, split, start)
    record["calls"] = [trial(mode, split, j) for j in range(start, start+BLOCK)]
    with path.open("x") as f:
        json.dump(record, f, separators=(",", ":"), allow_nan=False)
    print(index, mode, split, start, Counter(row["status"] for row in record["calls"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
