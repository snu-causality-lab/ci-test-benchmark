"""Sum observed training-phase costs for the leave-one-network-out rules."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from extension.summarize_networks import check_raw, digest, load_truth, require


def phase_cost(rows, rule):
    phase = "fixed" if rule == "fixed" else "search"
    scheduled = rows if phase == "fixed" else [r for r in rows if r["search_scheduled"]]
    complete = sum(r["failure_rate"] == 0 for r in scheduled) if phase == "fixed" else sum(
        r["search_success"] for r in scheduled)
    wall = [r[f"{phase}_wall_s"] for r in scheduled]
    cpu = [r[f"{phase}_cpu_s"] for r in scheduled if r[f"{phase}_cpu_s"] is not None]
    peaks = [r[f"{phase}_peak_mib"] for r in scheduled if r[f"{phase}_peak_mib"] is not None]
    return dict(
        scheduled_phases=len(scheduled), complete_phases=complete,
        warm_phases=sum(bool(r[f"{phase}_warm"]) for r in scheduled),
        summed_worker_wall_s=sum(wall),
        summed_observed_cpu_s=sum(cpu) if cpu else None,
        missing_cpu_phases=len(scheduled) - len(cpu),
        max_observed_rss_mib=max(peaks, default=None),
        missing_rss_phases=len(scheduled) - len(peaks),
    )


def selection_costs(plan, groups):
    peers = defaultdict(list)
    for case in plan["cases"]:
        peers[case["panel"]].append(case["id"])
    for case in plan["cases"]:
        name, panel = case["id"], case["panel"]
        source = [s for s in peers[panel] if s != name]
        methods = plan["panels"][panel]
        require(source and methods, "each selection requires peer networks and trials")
        for n in plan["n"]:
            for side, split in enumerate(("even_to_odd", "odd_to_even")):
                rows = [row for s in source for m in methods for row in groups[s, n, m][side::2]]
                for rule in ("fixed", "pilot"):
                    yield dict(case=name, panel=panel, n=n, split=split, rule=rule,
                               sources="|".join(source), eligible_methods=len(methods),
                               training_draws_per_source=len(range(side, plan["replicates"], 2)),
                               **phase_cost(rows, rule))


def runtimes(raw_dir):
    fields = ("cpu_model", "machine", "python", "numpy")
    slots = Counter()
    for path in raw_dir.glob("*.jsonl"):
        with path.open() as source:
            header = json.loads(next(source))
        slots[tuple(header.get(key) or "unknown" for key in fields)] += 1
    return [dict(zip(fields, values), shards=count) for values, count in sorted(slots.items())]


def run(plan_path, truth_dir, raw_dir, dest):
    require(not dest.exists(), "use a fresh output directory")
    plan = json.loads(plan_path.read_text())
    plan_hash = digest(plan_path)
    truth = load_truth(plan, truth_dir)
    groups, _, _, receipt = check_raw(plan, plan_hash, raw_dir, truth)
    hardware = runtimes(raw_dir)
    require(sum(r["shards"] for r in hardware) == receipt["blocks"], "different runtime shard count")
    rows = list(selection_costs(plan, groups))
    dest.mkdir(parents=True)
    path = dest / "selection-cost.csv"
    with path.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    receipt.update(plan_sha256=plan_hash, code_sha256=digest(Path(__file__)),
                   validation_code_sha256=digest(Path(__file__).with_name("summarize_networks.py")),
                   truth_sha256={name: design["sha256"] for name, design in truth.items()},
                   rows=len(rows), output_sha256=digest(path), runtimes=hardware,
                   wall_time_definition="Sum of observed training worker phase wall seconds, including "
                   "warm and cold phases and time spent in failed attempts. Concurrent trials overlap.",
                   rss_definition="Maximum observed cumulative worker high-water RSS. "
                   "Killed workers can lack counters.")
    (dest / "selection-cost.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("plan", "truth", "raw", "destination"):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    run(args.plan, args.truth, args.raw, args.destination)
