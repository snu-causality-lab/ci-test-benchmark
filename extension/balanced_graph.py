"""Compare balanced KCI after marginal HSIC on paired graphs."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

from extension import kci_dimension as settings, kci_grid, size_graph as prior
from extension.frequency import hsic, ng
from extension.summarize_networks import digest, require


MANIFEST = prior.base.ROOT / "suites/balanced-graph.json"
DESIGN = prior.base.ROOT / "docs/balanced-graph-plan.md"
PLAN = json.loads(MANIFEST.read_bytes())


def source():
    files = (MANIFEST, DESIGN, Path(__file__))
    code = prior.source() + settings.runner_hash("grid") + "".join(map(digest, files))
    return sha256(code.encode()).hexdigest()


def schedule():
    require(PLAN["base"] == prior.MANIFEST.name and digest(prior.MANIFEST) == PLAN["sha256"]
            and all(PLAN[k] == prior.PLAN[k] for k in ("prefix", "omega", "alpha", "split", "reference_archive_sha256"))
            and PLAN["n"] == [prior.PLAN["n"], prior.PLAN["prefix"]] and PLAN["bootstrap"] == 4000,
            "unexpected paired design")
    require(PLAN["method"] == "balanced_wide_1_gamma"
            and settings.PLAN["grid"][PLAN["method"]] == dict(rule="balanced_wide", ridge=1, mode="gamma")
            and settings.PLAN["rules"]["balanced_wide"] == ["1/sqrt(d)", 2], "KCI configuration changed")
    tasks = [dict(t, n=n, method=PLAN["method"]) for n in PLAN["n"] for t in prior.schedule()
             if t["method"] == prior.base.GRID["marginal"]]
    require(len(tasks) == 384, "incomplete schedule")
    return tasks


def test_query(adapter, x, y, z, rng):
    if z.shape[1] == 0:
        require(adapter == hsic.PLAN["marginal"], "wrong marginal test")
        return ng.run(adapter, x, y, z, rng)
    require(adapter == PLAN["method"], "wrong conditional test")
    # The dense Gamma approximation uses no random draws.
    return kci_grid.evaluate(settings.PLAN, adapter, x, y, z, seed=0)


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items()),
            "one CPU and the recorded environment required")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid task")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw / f"{index:04d}.json.gz"
    require(not path.exists(), "existing search")
    arcs, data = prior.population(task)
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  prefix_sha256=ng.data_digest(data[:PLAN["prefix"]]), manifest=digest(MANIFEST),
                  versions=ng.PINS, python=ng.platform.python_version())
    print(index, task, flush=True)
    record["search"] = hsic.search(data, task["method"], task["graph_id"], task["alpha"], test=test_query)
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
