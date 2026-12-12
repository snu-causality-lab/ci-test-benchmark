"""Verify result shards and report nominal and size-matched rejection."""

import argparse
import csv
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import norm

from .runner import eligible_methods, read_suite, variants

ALPHAS = (0.01, 0.05, 0.10)


def wilson(count, total):
    if not total:
        return None, None
    z = norm.ppf(0.975)
    rate = count / total
    denominator = 1 + z * z / total
    center = (rate + z * z / (2 * total)) / denominator
    half = (
        z
        * np.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
        / denominator
    )
    return max(0.0, center - half), min(1.0, center + half)


def reference_ranks(null, pvalues):
    """Count ties conservatively and include the evaluated draw in its rank."""
    return (1 + np.searchsorted(np.sort(null), pvalues, side="right")) / (1 + len(null))


def read_rows(path, suite, suite_sha, *, selected_shards=None):
    groups = defaultdict(dict)
    paired_data = {}
    files = sorted(path.glob("part-*.csv"))
    if selected_shards is not None:
        files = [
            file
            for file in files
            if int(file.stem.removeprefix("part-")) in selected_shards
        ]
    if not files:
        raise ValueError(f"no shards under {path}")
    shard_count = None
    shard_indices = set()
    contexts = set()
    for file in files:
        metadata = json.loads(file.with_suffix(".json").read_text())
        mode = metadata.get("execution_mode", "legacy_cold_worker")
        context_keys = (
            "execution_mode",
            "source_sha256",
            "versions",
            "threads",
            "python",
            "numpy",
        )
        contexts.add(
            json.dumps({key: metadata.get(key) for key in context_keys}, sort_keys=True)
        )
        if len(contexts) != 1:
            raise ValueError("mixed execution modes, code or environments in summary")
        shard = metadata["shard_index"]
        shard_count = metadata["shard_count"] if shard_count is None else shard_count
        if (
            metadata["suite_sha256"] != suite_sha
            or metadata["shard_count"] != shard_count
            or not 0 <= shard < shard_count
            or shard in shard_indices
        ):
            raise ValueError(f"unexpected suite or shard metadata: {file.name}")
        shard_indices.add(shard)
        shard_cases = {case["id"] for case in suite["cases"][shard::shard_count]}
        with file.open(newline="") as stream:
            for row in csv.DictReader(stream):
                row["execution_mode"] = mode
                case, split, alternative, strength, method = (
                    row["case"],
                    row["split"],
                    row["alternative"],
                    float(row["strength"]),
                    row["method"],
                )
                replicate = int(row["replicate"])
                if case not in shard_cases:
                    raise ValueError(f"case in wrong shard: {case}")
                key = (case, split, alternative, strength, method)
                if replicate in groups[key]:
                    raise ValueError(f"duplicate entry: {key!r} {replicate}")
                if row["status"] == "ok":
                    if not 0 <= float(row["pvalue"]) <= 1:
                        raise ValueError(f"invalid p-value: {key!r}")
                elif row["pvalue"]:
                    raise ValueError(f"failed call returned a p-value: {key!r}")
                groups[key][replicate] = row
                dataset = (case, split, alternative, strength, replicate)
                digest = row["data_sha256"]
                if not digest or paired_data.setdefault(dataset, digest) != digest:
                    raise ValueError(f"paired data mismatch: {dataset!r}")
    required_shards = (
        set(range(shard_count)) if selected_shards is None else set(selected_shards)
    )
    if shard_indices != required_shards:
        raise ValueError("missing shards")
    cases = [
        case
        for index, case in enumerate(suite["cases"])
        if index % shard_count in required_shards
    ]
    needed = {
        (case["id"], split, alt, strength, method): set(
            range(suite["replicates"][split])
        )
        for case in cases
        for split, alt, strength in variants(case)
        for method in eligible_methods(suite, case)
    }
    if groups.keys() != needed.keys():
        raise ValueError("missing or unexpected case/split/method/alternative")
    for key, replicates in needed.items():
        if groups[key].keys() != replicates:
            raise ValueError(f"missing or unexpected replicates for {key!r}")
    return groups


def completed_pvalues(rows):
    return {
        replicate: float(row["pvalue"])
        for replicate, row in rows.items()
        if row["status"] == "ok"
    }


def resource_stats(rows):
    successes = [row for row in rows.values() if row["status"] == "ok"]
    stats = {}
    for metric in ("wall_s", "cpu_s", "peak_rss_mib", "isolation_wall_s"):
        values = [float(row[metric]) for row in successes if row[metric]]
        stats[f"p50_{metric}"] = float(np.median(values)) if values else None
        stats[f"p95_{metric}"] = float(np.quantile(values, 0.95)) if values else None
    return stats


def decisions(groups):
    for key, rows in groups.items():
        case, split, _, _, method = key
        if split == "reference":
            continue
        values = completed_pvalues(rows)
        nominal = np.asarray(list(values.values()))
        ref = groups[(case, "reference", "null", 0.0, method)]
        null = list(completed_pvalues(ref).values())
        yield key, "nominal", values, nominal, len(null)
        if len(null) == len(ref):
            yield key, "matched", values, reference_ranks(null, nominal), len(null)


def summarize(groups):
    summaries, decisions_by_method = [], {}
    for key, calibration, replicates, p, n_ref in decisions(groups):
        case, split, alt, strength, method = key
        rows = groups[key]
        statuses = Counter(row["status"] for row in rows.values())
        resources = resource_stats(rows)
        for alpha in ALPHAS:
            min_reference_p = 1 / (n_ref + 1) if calibration == "matched" else None
            flags = p <= alpha
            k, n = int(flags.sum()), len(p)
            lower, upper = wilson(k, n)
            summaries.append(
                {
                    "case": case,
                    "split": split,
                    "alternative": alt,
                    "strength": strength,
                    "method": method,
                    "calibration": calibration,
                    "alpha": alpha,
                    "attempted": len(rows),
                    "completed": n,
                    "rejected": k,
                    "rejection_rate": k / n if n else None,
                    "conditional_mc95_low": lower,
                    "conditional_mc95_high": upper,
                    "all_attempts_low": k / len(rows),
                    "all_attempts_high": (k + len(rows) - n) / len(rows),
                    "statuses": json.dumps(statuses, sort_keys=True),
                    "reference_completed": n_ref,
                    "reference_grid_min_p": min_reference_p,
                    "reference_grid_allows_alpha": min_reference_p is None
                    or min_reference_p <= alpha,
                    "execution_mode": next(iter(rows.values())).get(
                        "execution_mode", "unknown"
                    ),
                    **resources,
                }
            )
            decision_key = (case, split, alt, strength, calibration, alpha)
            decisions_by_method.setdefault(decision_key, {})[method] = dict(
                zip(replicates, flags)
            )
    return summaries, decisions_by_method


def paired_differences(decisions_by_method):
    for key, methods in decisions_by_method.items():
        case, split, alt, strength, calibration, alpha = key
        if alpha != 0.05:
            continue
        for a, b in itertools.combinations(sorted(methods), 2):
            paired = sorted(methods[a].keys() & methods[b].keys())
            if not paired:
                continue
            diffs = np.asarray(
                [int(methods[a][i]) - int(methods[b][i]) for i in paired]
            )
            yield {
                "case": case,
                "split": split,
                "alternative": alt,
                "strength": strength,
                "calibration": calibration,
                "alpha": alpha,
                "method_a": a,
                "method_b": b,
                "both_completed": len(paired),
                "difference_a_minus_b": float(diffs.mean()),
                "conditional_mcse": float(diffs.std(ddof=1) / np.sqrt(len(diffs)))
                if len(diffs) > 1
                else None,
            }


def write_table(path, rows):
    with path.open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("suite", type=Path)
    cli.add_argument("raw", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--shards",
        type=int,
        nargs="+",
        help="report explicitly selected completed shards",
    )
    args = cli.parse_args()
    suite = read_suite(args.suite)
    suite_sha = hashlib.sha256(args.suite.read_bytes()).hexdigest()
    groups = read_rows(args.raw, suite, suite_sha, selected_shards=args.shards)
    summaries, pairable = summarize(groups)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "provenance.json").write_text(
        json.dumps(
            {
                "suite_sha256": suite_sha,
                "raw_directory": str(args.raw),
                "selected_shards": args.shards,
            },
            indent=2,
        )
        + "\n"
    )
    write_table(args.output / "metrics.csv", summaries)
    paired = list(paired_differences(pairable))
    if paired:
        write_table(args.output / "paired-differences.csv", paired)


if __name__ == "__main__":
    main()
