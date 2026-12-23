"""Paired, single-CPU discovery trials. One process handles a single manifest block."""

import argparse
from functools import lru_cache
from hashlib import sha256
from itertools import groupby
import json
import os
from pathlib import Path
import platform
from time import perf_counter, process_time

import numpy as np

from ci_benchmark.fci_graph import latent_model, run_fci, verify_fci_oracle
from ci_benchmark.graph import _monotone_observation, pc_stable
from ci_benchmark.methods import METHODS, run
from ci_benchmark.runner import data_digest, peak_rss_mib
from extension.discovery_models import model

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/discovery.json"
PLAN = json.loads(MANIFEST.read_text())
TARGET = (1, 2, (3,))


def source_id():
    files = [MANIFEST, Path(__file__).resolve(), ROOT / "extension/discovery_models.py",
             ROOT / "extension/one_cpu.py", *sorted((ROOT / "ci_benchmark").glob("*.py"))]
    return sha256(b"".join(str(f.relative_to(ROOT)).encode() + b"\0" +
                           sha256(f.read_bytes()).digest() for f in files)).hexdigest()


def schedule():
    if PLAN["replicates"] % PLAN["block"] or PLAN["block"] % (2 * len(PLAN["graph_seeds"])):
        raise ValueError("incomplete graph or parity block")
    return [(case, n, method, start)
            for n in PLAN["n"] for case in PLAN["cases"] for method in PLAN["panels"][case["panel"]]
            for start in range(0, PLAN["replicates"], PLAN["block"])]


def graph_seed(case, rep):
    seeds = PLAN["graph_seeds"]
    return seeds[(rep // 2) % len(seeds)] if case.get("random_graph") else 0


@lru_cache(maxsize=64)
def design(name, seed, fci):
    if fci:
        graph = latent_model(name)
        verify_fci_oracle(graph, PLAN["alpha"])
        labels = {(q.i, q.j, q.z): q.is_null for q in graph.query_bank}
        types = ("continuous",) * graph.effects.shape[0]
    else:
        graph = model(name, seed)
        labels, types = graph.labels, graph.types
    return graph, labels, types


def bank(labels, seed):
    rng = np.random.default_rng([PLAN["seed"], 11, seed])
    keys = sorted(labels)
    strata = lambda q: (len(q[2]), labels[q])
    selected = []
    for _, group in groupby(sorted(keys, key=strata), key=strata):
        pool = list(group)
        indices = rng.choice(len(pool), min(PLAN["per_order_and_truth"], len(pool)), replace=False)
        selected.extend(pool[k] for k in indices)
    return tuple(sorted(selected))


def draw(case, n, rep):
    seed = graph_seed(case, rep)
    graph, labels, types = design(case.get("model", case["id"]), seed, bool(case.get("fci")))
    stream = [PLAN["seed"], 12, case["stream"], n, rep]
    data = graph.sample(n, np.random.default_rng(stream))
    if case.get("monotone"):
        data = _monotone_observation(data)
    return graph, labels, types, data


def search(data, fci, ask):
    alpha, order = PLAN["alpha"], PLAN["max_order"]
    if fci:
        outcome = run_fci(data, ask, alpha, fas_depth=order, max_order=order)
        if outcome["status"] != "ok":
            raise ValueError(outcome["error"])
        return dict(edges=outcome["pag_edges"], requests=outcome["query_count"])
    result = pc_stable(data.shape[1], ask, alpha, order)
    return dict(edges=sorted(result.skeleton), requests=sum(result.calls_by_order),
                separators=[(i, j, z) for (i, j), z in sorted(result.sepsets.items())])


def wrong(p, is_null):
    return (p <= PLAN["alpha"]) == is_null


def trial(case, n, method, rep):
    _, labels, types, data = draw(case, n, rep)
    gseed = graph_seed(case, rep)
    fixed = bank(labels, gseed)
    focused = case["id"] == "mixed_sinks"
    fci = bool(case.get("fci"))
    trace, values = [], {}
    row = dict(case=case["id"], n=n, method=method, rep=rep, graph_seed=gseed,
               data_sha256=data_digest(data), trace=trace)

    def measure(i, j, z):
        key = i, j, z
        if key not in values:
            rng = np.random.default_rng([PLAN["seed"], 13, case["stream"], n, rep, i, j, *z])
            kinds = tuple(types[k] for k in (i, j, *z)) if METHODS[method].multitype else None
            values[key] = run(method, data[:, i], data[:, j], data[:, z], rng, column_types=kinds)
        return values[key]

    def live(i, j, z):
        trace.append((i, j, z))
        return measure(i, j, z)

    def attempt(call):
        try:
            return dict(status="ok", **call())
        except Exception as error:
            return dict(status="error", error=f"{type(error).__name__}: {str(error)[:400]}")

    wall, cpu = perf_counter(), process_time()
    row["live"] = attempt(lambda: search(data, fci, live))
    row.update(wall_s=perf_counter() - wall, cpu_s=process_time() - cpu,
               peak_mib=peak_rss_mib())
    # A single query has one answer throughout the trial. No truth enters the measured search.
    row["fixed"] = attempt(lambda: dict(p=[measure(*q) for q in fixed]))
    if focused:
        row["target"] = attempt(lambda: dict(p=measure(*TARGET)))

    def replay(key):
        def replace(i, j, z):
            return float(labels[key]) if (i, j, z) == key else measure(i, j, z)
        return dict(changed=key, **attempt(lambda: search(data, fci, replace)))

    if row["live"]["status"] == "ok":
        first = next((q for q in trace if wrong(values[q], labels[q])), None)
        if first is not None:
            row["first"] = replay(first)
        if focused and TARGET in trace and wrong(values[TARGET], labels[TARGET]):
            row["target_replay"] = row["first"] if first == TARGET else replay(TARGET)
    row["answers"] = [(*key, p) for key, p in sorted(values.items())]
    return row


def run_block(destination, index):
    if hasattr(os, "sched_getaffinity") and len(os.sched_getaffinity(0)) != 1:
        raise RuntimeError("bind the entire process to one CPU")
    case, n, method, start = schedule()[index]
    header = dict(index=index, source=source_id(), manifest=sha256(MANIFEST.read_bytes()).hexdigest(),
                  python=platform.python_version(), numpy=np.__version__, machine=platform.machine())
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{index:04d}.jsonl"
    partial = target.with_suffix(".partial")
    if target.exists():
        raise FileExistsError(target)
    with partial.open("x") as out:
        print(json.dumps(header), file=out, flush=True)
        for rep in range(start, start + PLAN["block"]):
            row = trial(case, n, method, rep)
            print(json.dumps(row, allow_nan=False), file=out, flush=True)
            print(index, rep, row["live"]["status"], round(row["wall_s"], 3), flush=True)
    partial.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, nargs="?")
    parser.add_argument("index", type=int, nargs="?")
    args = parser.parse_args()
    if args.path is None and args.index is None:
        print(len(schedule()))
    elif args.path is not None and args.index is not None and 0 <= args.index < len(schedule()):
        run_block(args.path, args.index)
    else:
        parser.error("provide an output directory and a valid zero-based block number")
