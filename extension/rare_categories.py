"""Change the category probabilities within two paired, nested sample sizes."""
import argparse
import json
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark import mixed_dgps as dgp
from extension import binary_sign as base
from extension.binary_sign import check, data_digest, digest, peak_rss_mib, seed_for

PLAN = base.ROOT/"docs/rare-categories-plan.md"
SEED = 792408621
COUNTS = {"null": 500, "alternative": 300}
METHODS = ("dg_lrt_tetrad", "bf_lrt_tetrad", "ffci_tetrad", "gfcm_author", "kci_rbf_delta", "mixcit_analytic")
CELLS = [(n, d) for n in (160, 256) for d in ("balanced", "rare")]
TYPES = dgp.FAMILIES["mixed_cont_nominal"]["column_types"]
REASONS = {"MixCIT stratum has too few rows for the local polynomial": "small_stratum",
           "MixCIT overlap variance is nonpositive or numerically zero": "overlap_variance"}


def metadata():
    return dict(source=base.source(), plan=digest(PLAN), worker=digest(Path(__file__)),
                python=platform.python_version(), packages={k: base.version(k) for k in base.PACKAGES})


def schedule():
    return [(m, s, j) for m in METHODS for s, n in COUNTS.items() for j in range(0, n, 100)]


def draw(design, split, rep):
    rng = np.random.default_rng(seed_for(SEED, "data", split, rep))
    z0, u = rng.standard_normal(256), rng.random(256)
    cuts = [.90, .98] if design == "rare" else [1/3, 2/3]
    z = np.column_stack([z0, np.searchsorted(cuts, u, side="right")])
    x = dgp._draw_normal_x(rng, z)
    y = dgp._draw_y(rng, x, z, "mixed_cont_nominal", .8 if split == "alternative" else 0.)
    return x, y, z


def trial(method, data, key):
    h = data_digest(*data)
    rng = np.random.default_rng(key)
    np.random.seed(key % 2**32)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        try:
            p = float(base.evaluate(method, *data, TYPES, rng))
            if not 0 <= p <= 1:
                raise FloatingPointError("invalid p-value")
            status = "ok"
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as exc:
            status, p = REASONS.get(str(exc), type(exc).__name__), None
        elapsed, seconds = perf_counter()-start, process_time()-cpu
    check(data_digest(*data) == h, "modified sample")
    return dict(p=p, status=status, cpu_s=seconds, wall_s=elapsed, peak_mib=peak_rss_mib(),
                warnings=len(notices), data_sha256=h)


def run(raw, index, smoke=False):
    check(len(os.sched_getaffinity(0)) == 1 and base.version("JPype1") == "1.6.0", "wrong runtime")
    check(0 <= index < len(schedule()), "unknown block")
    method, split, start = schedule()[index]
    rows = []
    for rep in range(start, start+(2 if smoke else 100)):
        samples = {s: draw(s, split, rep) for s in ("balanced", "rare")}
        key = seed_for(SEED, method, split, rep)
        for i in np.random.default_rng(seed_for(SEED, "order", split, rep)).permutation(4):
            n, design = CELLS[i]
            data = tuple(a[:n] for a in samples[design])
            rows.append(dict(n=n, design=design, rep=rep, key=key, **trial(method, data, key)))
    print(index, method, split, len(rows), sum(r["status"] != "ok" for r in rows))
    if smoke:
        check(any(r["status"] == "ok" for r in rows), "no valid call")
        return
    raw.mkdir(exist_ok=True, parents=True)
    with (raw/f"{index:04d}.json").open("x") as f:
        json.dump(dict(method=method, split=split, start=start, **metadata(), calls=rows),
                  f, allow_nan=False, separators=(",", ":"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("index", type=int)
    p.add_argument("--smoke", action="store_true")
    run(**vars(p.parse_args()))
