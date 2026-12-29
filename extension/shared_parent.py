"""Run the common-cause study on one CPU with fixed splits and paired settings."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np

from ci_benchmark.runner import data_digest, peak_rss_mib, seed_for
from extension import balanced_graph as balanced, budget_scale as budget, gcm_cv
from extension.balanced_graph import ng
from extension.summarize_networks import digest, require

ROOT = budget.ROOT
MANIFEST = ROOT / "suites/shared-parent.json"
DESIGN = ROOT / "docs/shared-parent-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())
GRID = {(m, str(v)): v for m, vs in budget.PLAN["grid"].items() for v in vs}
SETTINGS = [*GRID, *map(tuple, PLAN["extra"])]
CASES = [(w, d) for w in PLAN["omega"] for d in PLAN["dz"]]


def source():
    files = (MANIFEST, DESIGN, Path(__file__))
    code = balanced.source() + gcm_cv.source() + json.dumps(budget.sources(), sort_keys=True)
    return sha256((code + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    require(digest(budget.MANIFEST) == PLAN["grid_sha256"] and len(set(SETTINGS)) == len(SETTINGS) == 23
            and PLAN["n"] == 256 and PLAN["alpha"] == .05 and PLAN["omega"] == [.4, 1.6]
            and PLAN["dz"] == [2, 3] and set(PLAN["counts"]) == set(PLAN["correlations"]),
            "unexpected shared-parent grid")
    b = PLAN["block"]
    require(all(n % b == 0 for n in PLAN["counts"].values()), "incomplete block")
    return [(split, start) for split, count in PLAN["counts"].items() for start in range(0, count, b)]


def draw(split, rep, w, d):
    rng = np.random.default_rng(seed_for(PLAN["seed"], "data", split, rep))
    a, b, c, u, v = rng.standard_normal((5, PLAN["n"]))
    z = np.column_stack((a, b, c))[:, :d].copy()
    mean = PLAN["weight"] * (np.sin(w*a) + .7*(np.cos(a)-np.exp(-.5)))
    rho = PLAN["correlations"][split]
    return mean+u, mean+(rho*u+np.sqrt(1-rho**2)*v), z


def evaluate(method, setting, data, split, rep):
    keys = (PLAN["seed"], split, rep)
    if (method, setting) in GRID:
        return budget.grid_value(method, GRID[method, setting], data, keys)
    if (method, setting) == ("kci", balanced.PLAN["method"]):
        return balanced.test_query(setting, *data, None)
    if (method, setting) == ("gcm_krr", "cv"):
        return gcm_cv.evaluate(*data, seed_for(*keys, "folds"))[0]
    require((method, setting) == ("fisher_z", "ols"), "unexpected setting")
    return ng.run(method, *data, np.random.default_rng(seed_for("test", method, *keys)))


def ordered(split, rep, w, d):
    rng = np.random.default_rng(seed_for(PLAN["seed"], "order", split, rep, w, d))
    return [SETTINGS[i] for i in rng.permutation(len(SETTINGS))]


def payload(split, start, code):
    return dict(split=split, start=start, source=code, manifest=digest(MANIFEST),
                python=platform.python_version(), versions=ng.PINS, datasets=[])


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and pinned runtime required")
    jobs = schedule()
    require(0 <= index < len(jobs), "invalid index")
    from causallearn.utils.KCI.KCI import KCI_CInd  # noqa: F401
    from causallearn.utils.RCIT.RCIT import RCIT  # noqa: F401

    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{index:04d}.json"
    require(not path.exists(), "existing block")
    split, start = jobs[index]
    out = payload(split, start, source())
    for rep in range(start, start+PLAN["block"]):
        for w, d in CASES:
            data = draw(split, rep, w, d)
            h = data_digest(*data)
            for a in data:
                a.setflags(write=False)
            rows = []
            for method, setting in ordered(split, rep, w, d):
                result = budget.measure(evaluate, method, setting, data, split, rep)
                # Persist only exception classes, never path-bearing backend messages.
                status = result.get("error", result["status"])
                if status in {"ImportError", "MemoryError", "ModuleNotFoundError"}:
                    raise RuntimeError(status)
                rows.append(dict(method=method, setting=setting, status=status, p=result.get("p"),
                                 cpu_s=result["cpu_s"], wall_s=result["wall_s"],
                                 warnings=len(result["warnings"]), rss_mib=peak_rss_mib()))
            require(data_digest(*data) == h, "modified input")
            out["datasets"].append(dict(rep=rep, omega=w, dz=d, data_sha256=h, calls=rows))
    with path.open("x") as stream:
        json.dump(out, stream, separators=(",", ":"), allow_nan=False)
    print(index, split, start, len(out["datasets"]), peak_rss_mib())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
