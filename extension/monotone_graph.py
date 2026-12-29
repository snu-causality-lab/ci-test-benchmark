"""Collect fixed training queries or held-out searches on new additive tanh DAGs."""
import argparse
import gzip
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from extension import cv_graph, graph_settings as settings, graph_settings_scores
from extension.graph_settings import hsic, ng, prior
from extension.summarize_networks import digest, require

DESIGN = ng.layers.ROOT/"docs/monotone-plan.md"
PLAN = dict(ng.PLAN, seed=2026123008)
ALPHA = .05
METHODS = graph_settings_scores.SEARCH_METHODS
SUBSET = ("kci_causal_learn", settings.MEDIAN, settings.SMALL)


def source():
    files = (Path(__file__), DESIGN, ng.MANIFEST, hsic.MANIFEST, Path(graph_settings_scores.__file__))
    return sha256((settings.source()+cv_graph.source()+"".join(map(digest, files))).encode()).hexdigest()


def schedule():
    tasks = [dict(graph_id=g, **r) for g, r in enumerate(ng.layers.schedule(PLAN))]
    require(PLAN["seed"] != ng.PLAN["seed"] and PLAN["n"] == 256 and PLAN["nodes"] == [20]
            and PLAN["layers"] == 5 and PLAN["depth"] == 3 and PLAN["queries_per_search"] == 25000
            and PLAN["density"] == {"sparse": .4, "dense": .7} and PLAN["edge_weight_range"] == [.55, 1.]
            and PLAN["training_per_density"] == 12 and PLAN["evaluation_per_density"] == 24
            and len(tasks) == 72 and PLAN["paired_resamples"] == 4000, "different graph design")
    require(hsic.PLAN["marginal"] == "kci_causal_learn" and prior.queries.PLAN["alpha"] == ALPHA
            and METHODS == ("balanced_wide_1_gamma", "gcm_cv", "kci_causal_learn", "gcm_krr",
                            "kci_causal_learn_median", "gcm_krr_0.0001", "rcit_25", "rcit_100",
                            "rcot_25", "rcot_100"), "different test configurations")
    return tasks


def population(task):
    g = task["graph_id"]
    arcs, _, _ = ng.layers.population(PLAN, g, task)
    graph, noise = np.random.SeedSequence([PLAN["seed"], g]).spawn(2)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    shape = PLAN["n"], task["nodes"]
    data = np.random.default_rng(noise).standard_normal(shape)[:, np.argsort(labels)]
    for a, b, w in arcs:  # Before relabeling, sources are sorted in topological order.
        data[:, b] += w*np.tanh(data[:, a])
    return arcs, data


def stream(g):
    return 1_000_000+g


def order(g):
    rng = np.random.default_rng(settings.seed_for("monotone-graph", PLAN["seed"], g))
    return [METHODS[i] for i in rng.permutation(len(METHODS))]


def questions(task, arcs):
    return prior.queries.questions(task["nodes"], arcs, stream(task["graph_id"]))


def fixed(data, gid, q, method, arcs):
    if method in prior.PLAN["paired_reference"]:
        return prior.queries.call(data, method, gid, q)
    a, b, z, null = q
    parents_a = {i for i, j, _ in arcs if j == a}
    common = tuple(sorted(i for i, j, _ in arcs if j == b and i in parents_a))
    call = settings.fixed if method in settings.CONFIGS else prior.call
    return dict(call(data, gid, (a, b, z, common), method), null=null)


def search(data, gid, method):
    if method in settings.CONFIGS:
        return settings.search(data, gid, ALPHA, method)
    if method == prior.GCM:
        return cv_graph.search(data, dict(graph_id=gid, alpha=ALPHA))
    if method == prior.KCI:
        return hsic.search(data, method, gid, ALPHA, test=prior.balanced.test_query)
    require(method in prior.PLAN["paired_reference"], "unknown configuration")
    return hsic.search(data, method, gid, ALPHA)


def run(raw, index):
    require(len(ng.os.sched_getaffinity(0)) == 1 and all(ng.version(k) == v for k, v in ng.PINS.items())
            and all(p["num_threads"] == 1 for p in threadpool_info()), "wrong CPU, threads or environment")
    tasks = schedule()
    require(0 <= index < len(tasks), "invalid graph")
    task = tasks[index]
    raw.mkdir(parents=True, exist_ok=True)
    path = raw/f"{index:04d}.json.gz"
    require(not path.exists(), "refuse to overwrite")
    gid = stream(index)
    arcs, data = population(task)
    bank = questions(task, arcs) if task["split"] == "training" else None
    record = dict(shard=index, **task, arcs=arcs, data_sha256=ng.data_digest(data), source=source(),
                  design=digest(DESIGN), script=digest(Path(__file__)), versions=ng.PINS,
                  python=ng.platform.python_version(), fold_seed=prior.cv.fold_seed(gid), settings=[])
    for method in order(index):
        if bank is not None:
            entry = dict(method=method, calls=[fixed(data, gid, q, method, arcs) for q in bank])
            print(index, method, len(bank), sum(r["status"] != "ok" for r in entry["calls"]), flush=True)
        else:
            entry = dict(method=method, search=search(data, gid, method))
            print(index, method, entry["search"]["status"], len(entry["search"]["trace"]), flush=True)
        require(ng.data_digest(data) == record["data_sha256"], "input mutation")
        record["settings"].append(entry)
    payload = json.dumps(record, separators=(",", ":"), allow_nan=False).encode()
    with path.open("xb") as f:
        f.write(gzip.compress(payload, compresslevel=6, mtime=0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("index", type=int)
    run(**vars(p.parse_args()))
