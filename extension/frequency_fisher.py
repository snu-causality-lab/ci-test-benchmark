"""Add raw Fisher Z after HSIC on the archived PC-Stable frequency design."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from extension import frequency as base
from extension.frequency import hsic, ng
from extension.summarize_networks import digest, require


MANIFEST = base.ROOT / "suites/frequency-fisher.json"
DESIGN = base.ROOT / "docs/frequency-fisher-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())
METHOD = PLAN["method"]


def source():
    return sha256((base.source() + digest(MANIFEST) + digest(DESIGN) + digest(Path(__file__))).encode()).hexdigest()


def schedule():
    require(base.MANIFEST.name == PLAN["base"] and digest(base.MANIFEST) == PLAN["sha256"]
            and PLAN["marginal"] == base.GRID["marginal"] and METHOD == "fisher_z"
            and PLAN["schedule_from"] == "gcm_krr", "changed frequency design")
    tasks = [dict(t, method=METHOD) for t in base.schedule() if t["method"] == PLAN["schedule_from"]]
    require(len(tasks) == 216 and all(t["thresholds"] == base.GRID["alpha"] for t in tasks),
            "wrong Fisher Z schedule")
    return tasks


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and the recorded environment required")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid task")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json.gz"
    require(not path.exists(), "existing search")
    arcs, data = base.population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  manifest=digest(MANIFEST), versions=ng.PINS, python=ng.platform.python_version())
    with ng.multiprocessing.get_context("fork").Pool(1, maxtasksperchild=1) as pool:
        record["searches"] = [pool.apply(hsic.search, (data, METHOD, task["graph_id"], alpha))
                              for alpha in task["thresholds"]]
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))
    print(index, task["graph_id"], task["omega"], [(r["alpha"], r["status"]) for r in record["searches"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
