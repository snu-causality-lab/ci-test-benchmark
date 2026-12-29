"""Use raw-data HSIC at order zero on the existing nonlinear PC-Stable graphs."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from extension import nonlinear_graphs as ng
from extension.summarize_networks import digest, require

MANIFEST = ng.layers.ROOT / "suites/common-hsic.json"
PLAN = json.loads(MANIFEST.read_bytes())
BASE = ng.PLAN


def source():
    return sha256((ng.source() + digest(Path(__file__))).encode()).hexdigest()


def schedule():
    require(ng.MANIFEST.name == PLAN["base"] and digest(ng.MANIFEST) == PLAN["sha256"]
            and PLAN["marginal"] == "kci_causal_learn" and PLAN["raw_endpoints"]
            and sorted(PLAN["rerun"] + [PLAN["marginal"]]) == sorted(BASE["methods"]),
            "unexpected experiment design")
    # Schedule the slowest adapter first. Keep the original shard numbers.
    return [(i, task) for method in PLAN["rerun"] for i, task in enumerate(ng.schedule())
            if task["method"] == method]


def search(data, method, gid, alpha, *, test=ng.run):
    # ng.search transforms all columns for this one adapter. Map transformed endpoints
    # back to their untransformed columns for order zero only.
    lookup = {}
    if method == "normal_score_fisher_z":
        lookup = {z.tobytes(): x for z, x in zip(ng.layers.normal_scores(data).T, data.T, strict=True)}
        require(len(lookup) == data.shape[1], "nonunique rank columns")

    def combined(adapter, x, y, z, rng):
        if z.shape[1]:
            return test(adapter, x, y, z, rng)
        if lookup:
            x, y = lookup[x.tobytes()].copy(), lookup[y.tobytes()].copy()
        # causal-learn's approximate marginal test is deterministic at n=256.
        return test(PLAN["marginal"], x, y, z, rng)

    return ng.search(data, method, gid, alpha, test=combined)


def execute(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1, "one logical CPU required")
    require(all(ng.version(k) == v for k, v in ng.PINS.items()), "backend mismatch")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid shard")
    i, task = tasks[index]
    raw.mkdir(exist_ok=True, parents=True)
    path = raw / f"{i:04d}.json.gz"
    require(not path.exists(), "refuse to overwrite")
    arcs, data, _ = ng.population(task)
    header = dict(shard=i, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  manifest=digest(MANIFEST), versions=ng.PINS, python=ng.platform.python_version())
    with ng.multiprocessing.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
        rows = [pool.apply(search, (data, task["method"], task["graph_id"], a)) for a in BASE["alphas"]]
    with gzip.open(path, "xt", compresslevel=6) as stream:
        json.dump(dict(header, searches=rows), stream, allow_nan=False, separators=(",", ":"))
    print(i, digest(path), [s["status"] for s in rows])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    execute(args.raw, args.index)
