"""Replay method selection at the same recorded training-worker time ceiling."""

import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
import json
from math import fsum, isfinite
from pathlib import Path

import numpy as np

from extension import summarize_networks as stats


ARCHIVE_RECEIPT = Path(__file__).resolve().parents[1] / "results/networks/summary.json"
SPLITS = ("even_to_odd", "odd_to_even")
CONTRASTS = (
    ("pilot", "fixed"),
    ("pilot", "typed_default"),
    ("fixed", "typed_default"),
    ("pilot", "uniform"),
    ("full_pilot", "pilot"),
    ("full_pilot", "typed_default"),
)
METRICS = ("adj_f1", "oracle_f1")


@dataclass(frozen=True)
class Choice:
    weights: np.ndarray
    status: str
    rounds: int = 0
    spent_s: float = 0.0
    next_round_s: float | None = None
    failed_phases: int = 0


def affordable_prefix(seconds, budget):
    """Keep whole rounds in order, stopping at the first that exceeds the cap."""
    for stop, cost in enumerate(seconds, start=1):
        if fsum(seconds[:stop]) > budget:
            return stop - 1, fsum(seconds[:stop - 1]), cost
    return len(seconds), fsum(seconds), None


def source_rounds(plan, groups, peers, n, panel, parity):
    """One trial of each candidate on each peer, aligned by its original replicate."""
    return [
        [[groups[peer, n, method][rep] for method in panel] for peer in peers]
        for rep in range(parity, plan["replicates"], 2)
    ]


def round_costs(rounds, phase):
    field = phase + "_wall_s"
    return [fsum(row[field] for source in block for row in source) for block in rounds]


def choose(rounds, phase, seconds, budget, default_weights):
    count, spent, next_round = affordable_prefix(seconds, budget)
    if count == 0:
        return Choice(default_weights, "fallback_no_round", next_round_s=next_round)
    field = "balanced" if phase == "fixed" else "adj_f1"
    inputs = [[r[field] for r in source] for block in rounds[:count] for source in block]
    means = np.asarray(inputs, dtype=float).mean(axis=0)
    stats.require(np.isfinite(means).all(), "missing selection score for scheduled phase")
    weights = stats.winner_weights(means[None, :])[0]
    failed = sum((row["failure_rate"] > 0 if phase == "fixed" else not row["search_success"])
                 for block in rounds[:count] for source in block for row in source)
    return Choice(weights, "selected", count, spent, next_round, failed)


def get_choices(rounds, panel, typed_default):
    default = np.asarray([float(name == typed_default) for name in panel])
    stats.require(default.sum() == 1, "typed default is missing or repeated")
    fixed_seconds = round_costs(rounds, "fixed")
    search_seconds = round_costs(rounds, "search")
    budget = fsum(fixed_seconds)
    stats.require(isfinite(budget) and budget > 0, "invalid fixed-query worker time")
    result = {
        "fixed": choose(rounds, "fixed", fixed_seconds, budget, default),
        "pilot": choose(rounds, "search", search_seconds, budget, default),
        "full_pilot": choose(rounds, "search", search_seconds, fsum(search_seconds), default),
        "typed_default": Choice(default, "baseline"),
        "uniform": Choice(np.full(len(panel), 1 / len(panel)), "baseline"),
    }
    return budget, result


def choices_for_cell(meta, panel, budget, choices, target):
    for rule, choice in choices.items():
        row = dict(meta, rule=rule, status=choice.status, budget_worker_s=budget,
                   methods="|".join(name for name, w in zip(panel, choice.weights) if w > 0),
                   rounds_per_peer=choice.rounds,
                   scheduled_training_phases=choice.rounds * meta["peers"] * len(panel),
                   failed_training_phases=choice.failed_phases,
                   spent_worker_s=choice.spent_s, next_round_worker_s=choice.next_round_s)
        for metric in (*METRICS, "search_success"):
            values = target[metric] @ choice.weights
            row[metric] = float(values[0])
            stats.intervals(row, metric, values[1:])
        yield row


def add_contrasts(tables, pools, meta, choices, target):
    for left, right in CONTRASTS:
        name = f"{left}_minus_{right}"
        weights = choices[left].weights - choices[right].weights
        series = {metric: target[metric] @ weights for metric in METRICS}
        row = dict(meta, contrast=name)
        for metric, values in series.items():
            row[metric] = float(values[0])
            stats.intervals(row, metric, values[1:])
        tables["contrasts"].append(row)
        stratum = "oracle_exact" if meta["oracle_exact"] else "oracle_inexact"
        for pool in ("all", meta["panel"], stratum):
            pools[meta["split"], pool, name].append((meta["case"], series))


def overview_rows(pools):
    for (split, pool, contrast), cells in pools.items():
        row = dict(split=split, pool=pool, contrast=contrast,
                   cells=len(cells), networks=len({case for case, _ in cells}))
        for metric in METRICS:
            values = np.asarray([cell[metric] for _, cell in cells])
            means = values.mean(axis=0)
            row[metric] = float(means[0])
            stats.intervals(row, metric, means[1:])
        observed = np.asarray([cell["adj_f1"][0] for _, cell in cells])
        row.update(higher=int(np.count_nonzero(observed > 1e-12)),
                   tied=int(np.count_nonzero(abs(observed) <= 1e-12)),
                   lower=int(np.count_nonzero(observed < -1e-12)))
        yield row


def replay(plan, designs, groups):
    peers_by_panel = defaultdict(list)
    for case in plan["cases"]:
        peers_by_panel[case["panel"]].append(case["id"])
    all_trials = [row for group in groups.values() for row in group]
    stats.require(plan["replicates"] >= 4 and plan["replicates"] % 2 == 0,
                  "replay requires two equal nonempty splits")
    stats.require(all(r["search_scheduled"] for r in all_trials),
                  "all training and target searches must be scheduled")
    tables, pools = defaultdict(list), defaultdict(list)
    for parity, split in enumerate(SPLITS):
        for case_id, case in enumerate(plan["cases"]):
            name, panel_name = case["id"], case["panel"]
            panel = plan["panels"][panel_name]
            peers = [source for source in peers_by_panel[panel_name] if source != name]
            stats.require(len(peers) == 2, "budget replay requires exactly two training networks")
            for n in plan["n"]:
                rounds = source_rounds(plan, groups, peers, n, panel, parity)
                budget, choices = get_choices(rounds, panel, stats.TYPED_DEFAULT[panel_name])
                target = stats.bootstrap_scores(plan, case_id, n,
                                                [groups[name, n, method] for method in panel], 1 - parity)
                meta = dict(split=split, case=name, panel=panel_name, n=n, peers=len(peers),
                            sources="|".join(peers), target_draws=plan["replicates"] // 2,
                            oracle_exact=designs[name]["graph"] == designs[name]["oracle"])
                tables["choices"].extend(choices_for_cell(meta, panel, budget, choices, target))
                add_contrasts(tables, pools, meta, choices, target)
    tables["overview"] = list(overview_rows(pools))
    return tables


def run(plan_path, truth, raw, dest, archive_receipt):
    stats.require(not dest.exists(), "use a fresh output directory")
    plan = json.loads(plan_path.read_text())
    plan_hash = stats.digest(plan_path)
    designs = stats.load_truth(plan, truth)
    groups, _, _, receipt = stats.check_raw(plan, plan_hash, raw, designs)
    receipt.update(plan_sha256=plan_hash, truth_hashes={name: d["sha256"] for name, d in designs.items()},
                   summary_code_sha256=stats.digest(Path(stats.__file__)))
    published = json.loads(archive_receipt.read_text())
    stats.require(all(published.get(key) == value for key, value in receipt.items()),
                  "archive differs from the frozen run receipt")
    tables = replay(plan, designs, groups)
    dest.mkdir(parents=True)
    for name, rows in tables.items():
        with (dest / f"{name}.csv").open("x", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    receipt.update(archive_receipt_sha256=stats.digest(archive_receipt),
                   replay_code_sha256=stats.digest(Path(__file__)),
                   tables={name + ".csv": stats.digest(dest / (name + ".csv")) for name in tables},
                   units="summed recorded worker wall seconds of retained rounds",
                   training_ceiling="fixed rule's full observed training cost within each target and split",
                   order="ascending original source replicate; one draw per peer and all candidates per round",
                   fallback="use the typed default if the first round does not fit",
                   interval="paired target-draw bootstrap conditional on fixed choices and networks",
                   new_ci_calls=0)
    (dest / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "truth", "raw", "destination"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--archive-receipt", type=Path, default=ARCHIVE_RECEIPT)
    args = parser.parse_args()
    run(args.plan, args.truth, args.raw, args.destination, args.archive_receipt)
