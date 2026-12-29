"""Recompute both gamma tails for every marginal edge on the 72 nested samples."""
import argparse
from itertools import chain
import json
from pathlib import Path
from time import perf_counter, process_time
import warnings

import numpy as np
from scipy.stats import gamma

from extension import large_hsic as original, large_rcot
from extension.large_hsic import ng, size, PAIRS
from extension.summarize_networks import digest, require


PLAN = original.base.ROOT/"docs/hsic-tail-plan.md"
BACKEND = "374f7bffe16dfc91cd1cc39795e50020081b126ef147950f543ad345a479b2ea"
POSITIVE = original.GRID[:-1]
GRID = POSITIVE + tuple(10.**(-k) for k in chain(range(12, 21, 2), range(25, 101, 5), range(125, 301, 25)))


def schedule():
    tasks = original.schedule()+large_rcot.schedule()
    require(len({t["graph_id"] for t in tasks}) == 72 and len(set(GRID)) == len(GRID) == 45
            and min(GRID) > 0, "invalid tasks or grid")
    return tasks


def tails(stat, shape, scale):
    require(stat >= 0 and shape > 0 and scale > 0 and np.isfinite([stat, shape, scale]).all(), "invalid fit")
    a = float(1-gamma.cdf(stat, shape, scale=scale))
    b = float(gamma.sf(stat, shape, scale=scale))
    require(0 <= a <= 1 and 0 <= b <= 1 and abs(a-b) < 2e-12, "inconsistent gamma tails")
    return a, b


def fit(data, i, j):
    from causallearn.utils.KCI.KCI import KCI_UInd
    model = KCI_UInd(est_width="empirical", approx=True)
    x, y = model.kernel_matrix(data[:, [i]], data[:, [j]])
    stat, cx, cy = model.HSIC_V_statistic(x, y)
    shape, scale = model.get_kappa(cx, cy)
    return list(map(float, (stat, shape, scale, *tails(stat, shape, scale))))


def metadata(task, data):
    from causallearn.utils.KCI import KCI
    require(digest(Path(KCI.__file__)) == BACKEND and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "wrong backend or package versions")
    return dict(task=task, source=size.source(), plan=digest(PLAN), worker=digest(Path(__file__)), backend=BACKEND,
                versions=ng.PINS, python=ng.platform.python_version(), data=ng.data_digest(data))


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1, "use one CPU")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid graph")
    t = tasks[index]
    _, data = size.population(t)
    record = metadata(t, data)
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        start, cpu = perf_counter(), process_time()
        values = [fit(data, *pair) for pair in PAIRS]
        record.update(cpu_s=process_time()-cpu, wall_s=perf_counter()-start, rss_mib=ng.peak_rss_mib(),
                      warnings=len(notices), values=values)
    require(record["data"] == ng.data_digest(data), "modified sample")
    raw.mkdir(parents=True, exist_ok=True)
    with (raw/f"{index:04d}.json").open("x") as f:
        json.dump(record, f, allow_nan=False, separators=(",", ":"))
    print(index, len(values))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("index", type=int)
    run(**vars(p.parse_args()))
