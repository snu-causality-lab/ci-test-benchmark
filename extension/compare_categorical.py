"""Compare a categorical replay with its archived calls on identical inputs."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import decisions, read_rows
from ci_benchmark.runner import read_suite


def _shard_receipt(directory, shard):
    stem = f"part-{shard:03d}"
    metadata_path = directory / f"{stem}.json"
    metadata = json.loads(metadata_path.read_text())
    with (directory / f"{stem}.csv").open("rb") as stream:
        csv_sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "csv_sha256": csv_sha,
        "metadata_sha256": hashlib.sha256(metadata_path.read_bytes()).hexdigest(),
        "source_sha256": metadata["source_sha256"],
        "execution_mode": metadata["execution_mode"],
    }


def compare(suite_path, archived, replay, shards):
    suite = read_suite(suite_path)
    suite_sha = hashlib.sha256(suite_path.read_bytes()).hexdigest()
    old = read_rows(archived, suite, suite_sha, selected_shards=shards)
    new = read_rows(replay, suite, suite_sha, selected_shards=shards)
    if old.keys() != new.keys():
        raise ValueError("Categorical replay changed the schedule")

    receipts = {}
    for shard in shards:
        archived_run = _shard_receipt(archived, shard)
        corrected_run = _shard_receipt(replay, shard)
        if archived_run["source_sha256"] == corrected_run["source_sha256"]:
            raise ValueError(f"Expected a distinct corrected source for shard {shard}")
        if archived_run["execution_mode"] != corrected_run["execution_mode"]:
            raise ValueError(f"Execution mode changed for shard {shard}")
        receipts[shard] = {"archived": archived_run, "corrected": corrected_run}

    changes = {}
    for key in sorted(old):
        case, split, alternative, strength, method = key
        changed = increased = decreased = 0
        for replicate, before in old[key].items():
            after = new[key][replicate]
            if before["data_sha256"] != after["data_sha256"]:
                raise ValueError(f"Data changed for {key} repeat {replicate}")
            if before["status"] != "ok" or after["status"] != "ok":
                raise ValueError(f"Incomplete categorical replay for {key} repeat {replicate}")
            p_old, p_new = float(before["pvalue"]), float(after["pvalue"])
            changed += p_old != p_new
            increased += p_new > p_old
            decreased += p_new < p_old
        if method != "g2_stratified_perm" and changed:
            raise ValueError(f"Control p-values changed for {key}")
        changes[key] = {
            "case": case, "split": split, "alternative": alternative,
            "strength": strength, "method": method, "calls": len(old[key]),
            "pvalues_changed": changed, "pvalues_increased": increased,
            "pvalues_decreased": decreased,
        }

    old_decisions = {
        (key, mode): dict(zip(ordinals, p))
        for key, mode, ordinals, p, _ in decisions(old)
    }
    for key, mode, ordinals, p, _ in decisions(new):
        before = np.asarray([old_decisions[key, mode][i] for i in ordinals])
        changes[key][mode] = {
            str(alpha): {
                "archived_rejections": int((before <= alpha).sum()),
                "replay_rejections": int((p <= alpha).sum()),
                "rejections_changed": int(((p <= alpha) != (before <= alpha)).sum()),
            }
            for alpha in (.01, .05, .10)
        }
    return {
        "suite_sha256": suite_sha,
        "shards": receipts,
        "comparisons": list(changes.values()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("archived", type=Path)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--shards", type=int, nargs="+", required=True)
    args = parser.parse_args()
    result = compare(args.suite, args.archived, args.replay, args.shards)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
