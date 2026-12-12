"""Check frozen holdout summaries against their complete raw shards."""

import argparse
import csv
import hashlib
import itertools
import json
import math
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist, quantiles, stdev

import numpy as np

from ci_benchmark.metrics import ALPHAS, read_rows
from ci_benchmark.runner import read_suite, seed_for


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def records(path, key, *, optional=False):
    index = {}
    if optional and not path.exists():
        return index
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(
            reader.fieldnames
        ):
            raise ValueError(f"missing or repeated column names in {path}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"malformed row in {path} at line {reader.line_num}")
            identifier = key(row)
            if identifier in index:
                raise ValueError(f"duplicate key in {path}: {identifier!r}")
            index[identifier] = row
    return index


def take(index, key, artifact):
    try:
        return index.pop(key)
    except KeyError as exc:
        raise ValueError(f"missing {artifact} row: {key!r}") from exc


def expect(row, key, **fields):
    for name, wanted in fields.items():
        observed = row[name]
        if type(wanted) is float:
            agrees = math.isclose(float(observed), wanted, rel_tol=0, abs_tol=1e-12)
        else:
            agrees = observed == ("" if wanted is None else str(wanted))
        if not agrees:
            raise ValueError(f"{key!r}: {name} is {observed!r}, expected {wanted!r}")


def exhaustive(index, artifact):
    if index:
        raise ValueError(f"unexpected {artifact} row: {next(iter(index))!r}")


def pvalues(rows):
    return {i: float(row["pvalue"]) for i, row in rows.items() if row["status"] == "ok"}


def condition(row):
    return row["case"], row["split"], row["alternative"], float(row["strength"])


def wilson(count, completed):
    if not completed:
        return None, None
    rate = count / completed
    z = NormalDist().inv_cdf(0.975)
    denominator = 1 + z * z / completed
    midpoint = (rate + z * z / (2 * completed)) / denominator
    radius = z * math.sqrt((rate * (1 - rate) + z * z / (4 * completed)) / completed)
    radius /= denominator
    return max(0.0, midpoint - radius), min(1.0, midpoint + radius)


def check_metrics(groups, references, summary_dir):
    artifact = "metrics.csv"
    index = records(
        summary_dir / artifact,
        lambda r: (*condition(r), r["method"], r["calibration"], float(r["alpha"])),
    )
    total = len(index)
    decisions, evaluations = defaultdict(dict), {}
    for key, rows in groups.items():
        case, split, alt, strength, method = key
        if split == "reference":
            continue
        values = pvalues(rows)
        evaluations[key] = values
        reference = references[case, method]
        ranks = sorted(reference.values())
        ref_size = len(groups[case, "reference", "null", 0.0, method])
        streams = {"nominal": values}
        if len(reference) == ref_size:
            streams["matched"] = {
                i: (1 + bisect_right(ranks, p)) / (1 + ref_size)
                for i, p in values.items()
            }
        statuses = Counter(row["status"] for row in rows.values())
        for calibration, stream in streams.items():
            for alpha in ALPHAS:
                row_key = (*key, calibration, alpha)
                row = take(index, row_key, artifact)
                flags = {i: p <= alpha for i, p in stream.items()}
                rejected, completed, attempted = (
                    sum(flags.values()),
                    len(flags),
                    len(rows),
                )
                low, high = wilson(rejected, completed)
                expect(
                    row,
                    row_key,
                    attempted=attempted,
                    completed=completed,
                    rejected=rejected,
                    rejection_rate=rejected / completed if completed else None,
                    conditional_mc95_low=low,
                    conditional_mc95_high=high,
                    all_attempts_low=rejected / attempted,
                    all_attempts_high=(rejected + attempted - completed) / attempted,
                    reference_completed=len(reference),
                    execution_mode=next(iter(rows.values()))["execution_mode"],
                )
                if json.loads(row["statuses"]) != dict(statuses):
                    raise ValueError(
                        f"{row_key!r}: status counts differ from raw calls"
                    )
                if alpha == 0.05:
                    decisions[case, split, alt, strength, calibration][method] = flags
    exhaustive(index, artifact)
    return total, decisions, evaluations


def bootstrap_bounds(seed, reference, evaluation, repeats):
    # At alpha=1/20, count ranks satisfying 20*(1 + ties_and_smaller) <= R+1.
    rank = (len(reference) + 1) // 20
    if rank == 0:
        return 0.0, 0.0

    rng = np.random.default_rng(seed)
    contrasts = []
    for _ in range(repeats):
        ref_draw = reference[rng.integers(len(reference), size=len(reference))]
        eval_draw = evaluation[rng.integers(len(evaluation), size=len(evaluation))]
        thresholds = np.sort(ref_draw, axis=0)[rank - 1]
        rejected_a, rejected_b = np.count_nonzero(eval_draw < thresholds, axis=0)
        contrasts.append((int(rejected_a) - int(rejected_b)) / len(evaluation))
    if repeats == 1:
        return contrasts[0], contrasts[0]
    cuts = quantiles(contrasts, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def check_pairs(references, decisions, evaluations, summary_dir, suite_seed):
    paired_file = "paired-differences.csv"
    bootstrap_file = "paired-bootstrap.csv"
    pairs = records(
        summary_dir / paired_file,
        lambda r: (*condition(r), r["calibration"], r["method_a"], r["method_b"]),
        optional=True,
    )
    bootstrap = records(
        summary_dir / bootstrap_file,
        lambda r: (*condition(r), r["method_a"], r["method_b"]),
        optional=True,
    )
    totals = {paired_file: len(pairs), bootstrap_file: len(bootstrap)}
    draws = set()
    for key, methods in decisions.items():
        case, split, alt, strength, calibration = key
        for a, b in itertools.combinations(sorted(methods), 2):
            common = methods[a].keys() & methods[b].keys()
            if not common:
                continue
            pair_key = (*key, a, b)
            differences = [int(methods[a][i]) - int(methods[b][i]) for i in common]
            expect(
                take(pairs, pair_key, paired_file),
                pair_key,
                alpha=0.05,
                both_completed=len(common),
                difference_a_minus_b=sum(differences) / len(common),
                conditional_mcse=(
                    stdev(differences) / math.sqrt(len(common))
                    if len(common) > 1
                    else None
                ),
            )
            if calibration == "matched":
                bootstrap_key = (case, split, alt, strength, a, b)
                row = take(bootstrap, bootstrap_key, bootstrap_file)
                ref_a, ref_b = references[case, a], references[case, b]
                eval_a = evaluations[case, split, alt, strength, a]
                eval_b = evaluations[case, split, alt, strength, b]
                reference_ids = sorted(ref_a.keys() & ref_b.keys())
                repeats = int(row["bootstrap_draws"])
                if repeats < 1:
                    raise ValueError(f"{bootstrap_key!r}: nonpositive bootstrap draw count")
                draws.add(repeats)
                lower, upper = bootstrap_bounds(
                    seed_for("bootstrap", suite_seed, *bootstrap_key),
                    np.asarray([(ref_a[i], ref_b[i]) for i in reference_ids]),
                    np.asarray([(eval_a[i], eval_b[i]) for i in sorted(common)]),
                    repeats,
                )
                expect(
                    row,
                    bootstrap_key,
                    alpha=0.05,
                    reference_both_completed=len(reference_ids),
                    evaluation_both_completed=len(common),
                    bootstrap_p025=lower,
                    bootstrap_p975=upper,
                )
    if len(draws) > 1:
        raise ValueError("bootstrap draw count is inconsistent")
    exhaustive(pairs, paired_file)
    exhaustive(bootstrap, bootstrap_file)
    return totals, next(iter(draws), None)


def check_calibration(groups, references, summary_dir):
    artifact = "calibration.csv"
    index = records(summary_dir / artifact, lambda r: (r["case"], r["method"]))
    total = len(index)
    for (case, split, _, _, method), rows in groups.items():
        if split != "null":
            continue
        key = (case, method)
        values = sorted(pvalues(rows).values())
        reference = sorted(references[key].values())
        attempted = len(groups[case, "reference", "null", 0.0, method])
        count = len(values)
        floor, minimum = min(reference, default=None), min(values, default=None)
        complete = len(reference) == attempted
        expect(
            take(index, key, artifact),
            key,
            attempted=len(rows),
            completed=count,
            distinct_pvalues=len(set(values)),
            fraction_at_zero=values.count(0) / count if count else None,
            fraction_at_one=values.count(1) / count if count else None,
            max_cdf_excess_over_uniform=(
                max(0.0, max(i / count - p for i, p in enumerate(values, 1)))
                if count
                else None
            ),
            max_cdf_deficit_below_uniform=(
                max(0.0, max(p - i / count for i, p in enumerate(values)))
                if count
                else None
            ),
            reference_attempted=attempted,
            reference_completed=len(reference),
            reference_distinct_pvalues=len(set(reference)),
            reference_min_raw_p=floor,
            reference_count_at_min=reference.count(floor),
            matched_p_if_raw_p_is_zero=(
                (1 + reference.count(0)) / (1 + attempted) if complete else None
            ),
            evaluation_min_raw_p=minimum,
            evaluation_min_matched_p=(
                (1 + bisect_right(reference, minimum)) / (1 + attempted)
                if complete and minimum is not None
                else None
            ),
        )
    exhaustive(index, artifact)
    return total


def shard_platform(metadata):
    recovery = metadata.get("recovery")
    recorded_runs = (
        [component["metadata"] for component in recovery["components"]]
        if recovery is not None
        else [metadata]
    )
    platforms = {(run["host"], run["platform"]) for run in recorded_runs}
    if len(platforms) != 1:
        raise ValueError(f"shard {metadata['shard_index']} spans host or platform changes")
    host, platform = platforms.pop()
    if not host or not platform:
        raise ValueError(f"shard {metadata['shard_index']} lacks execution platform")
    return {"host": host, "platform": platform}


def verify(suite_path, raw, summary, shards):
    suite_sha = digest(suite_path)
    provenance = json.loads((summary / "provenance.json").read_text())
    if (
        provenance["suite_sha256"] != suite_sha
        or provenance["selected_shards"] != shards
    ):
        raise ValueError(
            "summary provenance disagrees with the suite or selected shards"
        )
    suite = read_suite(suite_path)
    groups = read_rows(raw, suite, suite_sha, selected_shards=shards)
    references = {
        (case, method): pvalues(rows)
        for (case, split, _, _, method), rows in groups.items()
        if split == "reference"
    }
    metrics_count, decisions, evaluations = check_metrics(groups, references, summary)
    counts, draws = check_pairs(references, decisions, evaluations, summary, suite["seed"])
    counts.update(
        {
            "metrics.csv": metrics_count,
            "calibration.csv": check_calibration(groups, references, summary),
        }
    )
    case_stats = defaultdict(Counter)
    for (case, _, _, _, _), rows in groups.items():
        case_stats[case].update(row["status"] for row in rows.values())
    raw_files = sorted(
        file
        for file in raw.glob("part-*.csv")
        if shards is None or int(file.stem.removeprefix("part-")) in shards
    )
    shard_receipts, case_platforms = {}, {}
    for file in raw_files:
        sidecar = file.with_suffix(".json")
        metadata = json.loads(sidecar.read_text())
        platform = shard_platform(metadata)
        for case in suite["cases"][metadata["shard_index"] :: metadata["shard_count"]]:
            case_platforms[case["id"]] = platform
        shard_receipts[file.stem] = {
            "csv_sha256": digest(file),
            "metadata_sha256": digest(sidecar),
        }
    return {
        "suite_sha256": suite_sha,
        "selected_shards": shards,
        "shard_count": len(raw_files),
        "calls": sum(sum(statuses.values()) for statuses in case_stats.values()),
        "successful_calls": sum(statuses["ok"] for statuses in case_stats.values()),
        "statuses_by_case": dict(case_stats),
        "platforms_by_case": case_platforms,
        "summary_rows": counts,
        "bootstrap_draws": draws,
        "summary_sha256": {
            name: digest(summary / name)
            for name in sorted({"provenance.json", *counts})
            if (summary / name).exists()
        },
        "raw_shards": shard_receipts,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--shards", type=int, nargs="+")
    args = parser.parse_args()
    report = json.dumps(
        verify(args.suite, args.raw, args.summary, args.shards), indent=2
    )
    with args.output.open("x") as stream:
        stream.write(report + "\n")


if __name__ == "__main__":
    main()
