"""Run PC-Stable with cross-validated GCM and the same marginal HSIC decisions."""

import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from threadpoolctl import threadpool_info

from extension import balanced_graph as balanced, gcm_cv as cv
from extension.frequency import ROOT, hsic, ng
from extension.summarize_networks import digest, require


MANIFEST = ROOT / "suites/cv-graph.json"
DESIGN = ROOT / "docs/cv-graph-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())
METHOD = PLAN["method"]


def source():
    files = (MANIFEST, DESIGN, Path(__file__))
    return sha256((balanced.source() + cv.source() + "".join(map(digest, files))).encode()).hexdigest()


def schedule():
    cv.schedule()
    require(digest(cv.MANIFEST) == PLAN["cv_manifest"] and digest(balanced.MANIFEST) == PLAN["balanced_manifest"]
            and PLAN["n"] == cv.PLAN["n"] == balanced.PLAN["prefix"]
            and all(PLAN[k] == balanced.PLAN[k] for k in ("omega", "alpha", "split", "bootstrap"))
            and PLAN["comparators"] == ["gcm_krr", balanced.PLAN["method"], hsic.PLAN["marginal"]]
            and METHOD == "gcm_cv", "different graph or CV design")
    for name, directory in (("frequency", ROOT / "results/frequency"), ("balanced", ROOT / "results/frequency/balanced")):
        record = json.loads((directory / "summary.json").read_bytes())
        require(record["archive_sha256"] == PLAN[name + "_archive"], "changed archive")
    tasks = [dict(task, method=METHOD) for task in balanced.schedule() if task["n"] == PLAN["n"]]
    require(len(tasks) == 192 and len({t["graph_id"] for t in tasks}) == 48, "incorrect evaluation subset")
    return tasks


def conditional(x, y, z, graph_id):
    require(z.shape[1] > 0, "conditional query required")
    return cv.evaluate(x, y, z, graph_id)[0]


def search(data, task):
    def test(adapter, x, y, z, rng):
        if z.shape[1]:
            require(adapter == METHOD, "wrong conditional adapter")
            return conditional(x, y, z, task["graph_id"])
        require(adapter == hsic.PLAN["marginal"], "wrong HSIC adapter")
        return ng.run(adapter, x, y, z, rng)

    return hsic.search(data, METHOD, task["graph_id"], task["alpha"], test=test)


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "check CPU, threads and versions")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid task")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json.gz"
    require(not path.exists(), "existing search")
    arcs, data = balanced.prior.population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  prefix_sha256=ng.data_digest(data), manifest=digest(MANIFEST),
                  versions=ng.PINS, python=ng.platform.python_version())
    print(index, task, flush=True)
    record["search"] = search(data, task)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))
    r = record["search"]
    print(index, r["status"], len(r["trace"]), r["cpu_s"], r["wall_s"], r["rss_mib"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
