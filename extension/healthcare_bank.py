"""Evaluate every distinct HEALTHCARE oracle query on the original paired draws."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path

from extension import networks
from extension import network_matched_bank as matched
from extension.network_truth import Network
from extension.summarize_networks import digest, require


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "suites/healthcare-bank.json"
PRIOR = ROOT / "results/networks"


def design():
    spec = json.loads(MANIFEST.read_bytes())
    plan = matched.read_json(ROOT / "suites/networks.json", spec["archive_plan_sha256"])
    archive = matched.read_json(PRIOR / "summary.json", spec["archive_summary_sha256"])
    require(networks.source_id() == archive["source_sha256"], "network implementation changed")
    return spec, plan, archive


def schedule(plan, spec):
    return [(idx, n, method, start) for idx, (case, n, method, start) in enumerate(networks.schedule(plan))
            if case["id"] == spec["case"] and case["panel"] == spec["panel"]]


def prepare(models, truth_dir, spec, plan, archive):
    name = spec["case"]
    model = models / name
    previous = matched.read_json(PRIOR / "matched-bank/banks.json", spec["matched_banks_sha256"])[name]
    require({p.name: digest(p) for p in model.glob("*.txt")} == previous["model_files"], "model mismatch")
    truth = matched.read_json(truth_dir / f"{name}.json", archive["truth_hashes"][name])
    network = Network(model)
    trace = matched.population_trace(network, truth, plan["alpha"], plan["max_order"])
    require(len(trace) == truth["search_oracle_queries"] == spec["oracle_queries"],
            "duplicate or missing oracle query")
    coverage = Counter(f"{'null' if label else 'alternative'}_order_{len(z)}"
                       for (i, j, z), label in trace.items())
    require(coverage == previous["trace_coverage"], "oracle order or class counts differ")
    bank = [dict(i=i, j=j, z=list(z), is_null=label) for (i, j, z), label in trace.items()]
    task = dict(truth, bank=bank)
    networks.query_keys(task, plan["max_order"])
    return network, task


def source():
    paths = [Path(__file__), Path(matched.__file__), ROOT / "extension/network_truth.py"]
    return sha256("".join(digest(p) for p in paths).encode()).hexdigest()


def header(spec, archive, index, task, raw, bank):
    old_index, n, method, start = task
    return dict(index=index, case=spec["case"], n=n, method=method, start=start,
                original=digest(raw / f"{old_index:04d}.jsonl"), manifest=digest(MANIFEST),
                source=source(), network_source=archive["source_sha256"],
                bank=sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest())


def run(models, truth_dir, data, raw, destination, index):
    if hasattr(os, "sched_getaffinity"):
        require(len(os.sched_getaffinity(0)) == 1, "bind worker to one logical CPU")
    spec, plan, archive = design()
    tasks = schedule(plan, spec)
    require(0 <= index < len(tasks), "unknown HEALTHCARE block")
    task = tasks[index]
    old_index, n, method, start = task
    name = spec["case"]
    _, truth = prepare(models, truth_dir, spec, plan, archive)
    folder = data / name
    require(digest(folder / "schema.tsv") == archive["schema_sha256"][name], "schema mismatch")
    cards = networks.read_schema(folder / "schema.tsv", truth)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{index:04d}.jsonl"
    require(not target.exists(), "use a fresh output")
    partial = target.with_suffix(".partial")
    worker = networks.Worker(method, truth, plan, plan["max_queries"])
    try:
        with (raw / f"{old_index:04d}.jsonl").open() as original, partial.open("x") as out:
            meta = json.loads(next(original))
            require((meta["index"], meta["case"], meta["n"], meta["method"], meta["start"]) ==
                    (old_index, name, n, method, start) and meta["source_sha256"] == archive["source_sha256"]
                    and meta["plan_sha256"] == spec["archive_plan_sha256"], "wrong archived block")
            print(json.dumps(header(spec, archive, index, task, raw, truth["bank"])), file=out)
            for rep, line in zip(range(start, start + plan["block"]), original, strict=True):
                old = json.loads(line)
                values, constant, missing = networks.read_draw(folder / f"n{n}-r{rep:02d}.bin", n, cards)
                require(old["rep"] == rep and old["data_sha256"] == networks.data_digest(values),
                        "archived sample mismatch")
                draw = networks.Draw(values, constant, missing, truth["types"],
                                     (plan["seed"], matched.source_key(name), n, rep))
                fixed = worker.execute("fixed", draw, truth["bank"])
                row = dict(rep=rep, data_sha256=old["data_sha256"], fixed=fixed)
                print(json.dumps(row, allow_nan=False), file=out, flush=True)
        partial.rename(target)
    finally:
        worker.close(graceful=True)
    print(index, n, method, start, digest(target), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("models", "truth", "data", "raw", "destination"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("index", type=int)
    args = parser.parse_args()
    run(args.models, args.truth, args.data, args.raw, args.destination, args.index)
