"""Verify replay coverage, pair inputs, and summarize calibration and contrasts."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import reference_ranks, wilson, write_table
from ci_benchmark.runner import seed_for
from extension.mixed_replay import SPLITS, workload
from extension.replay_statistics import ORACLE_METHODS


def load(manifest, raw):
    content = manifest.read_bytes()
    suite, manifest_hash = json.loads(content), sha256(content).hexdigest()
    oracle_case, = [case for case in suite["cases"] if case["id"] == suite["oracle"]["case"]]
    oracle_n = sum(suite["replicates"][oracle_case["source"]][split] for split in SPLITS[1:])
    shards = {"native": len(suite["cases"]), "oracle": -(-oracle_n // suite["oracle"]["chunk_size"])}
    expected = {f"{mode}-{index:03d}" for mode, count in shards.items() for index in range(count)}
    for extension in ("csv", "json"):
        if {path.stem for path in raw.glob(f"*.{extension}")} != expected:
            raise ValueError(f"incomplete replay {extension} shards")
    rows, metadata, data = {}, {}, {}
    for mode, count in shards.items():
        for index in range(count):
            case, observations = workload(suite, mode, index)
            methods = suite["methods"][case["source"]] if mode == "native" else ORACLE_METHODS
            schedule = {(case["id"], split, rep, method) for split, rep in observations for method in methods}
            key = f"{mode}-{index:03d}"
            csv_path = raw / f"{key}.csv"
            mark = json.loads(csv_path.with_suffix(".json").read_text())
            if mark["manifest_sha256"] != manifest_hash or mark["raw_sha256"] != sha256(csv_path.read_bytes()).hexdigest():
                raise ValueError(f"manifest or raw checksum mismatch: {key}")
            if len(mark["cpu_affinity"]) != 1:
                raise ValueError(f"uncontrolled CPU affinity: {key}")
            metadata[key] = mark
            with csv_path.open(newline="") as stream:
                for row in csv.DictReader(stream):
                    identifier = (row["case"], row["split"], int(row["replicate"]), row["method"])
                    schedule.remove(identifier)
                    digest = row["data_sha256"]
                    if len(digest) != 64 or data.setdefault(identifier[:3], digest) != digest:
                        raise ValueError(f"methods did not receive the same data: {identifier}")
                    p = float(row["pvalue"]) if row["pvalue"] else None
                    if row["status"] == "ok":
                        if p is None or not 0 <= p <= 1:
                            raise ValueError(f"invalid successful p-value: {identifier}")
                    elif p is not None:
                        raise ValueError(f"failed run included a p-value: {identifier}")
                    if mode == "oracle" and p is not None:
                        draws, rank = int(row["resamples"]), int(row["exceedances"])
                        if draws != suite["oracle"]["draws"] or not 0 <= rank <= draws or p != (1 + rank) / (1 + draws):
                            raise ValueError(f"invalid CRT rank: {identifier}")
                    rows[mode, *identifier] = row
            if schedule:
                raise ValueError(f"missing scheduled replay rows in {key}")
    scopes = {json.dumps({k: m[k] for k in ("code_sha256", "author_source_sha256", "backend_versions", "dagsampler", "networkx")}, sort_keys=True)
              for m in metadata.values()}
    if len(scopes) != 1:
        raise ValueError("mixed code or environments in replay")
    case_hashes = defaultdict(set)
    for (case, split, rep), digest in data.items():
        if digest in case_hashes[case]:
            raise ValueError(f"reused observed data in {case}/{split}/{rep}")
        case_hashes[case].add(digest)
    exact, compared, max_error = 0, 0, 0.0
    for (mode, *identifier), row in rows.items():
        if mode == "oracle" and row["status"] == "ok":
            native = rows["native", *identifier]
            if native["status"] != "ok":
                raise ValueError(f"native comparison failed: {identifier}")
            left, right = float(native["pvalue"]), float(row["native_pvalue"])
            if not isclose(left, right, rel_tol=1e-10, abs_tol=1e-12) or (left <= suite["alpha"]) != (right <= suite["alpha"]):
                raise ValueError(f"raw-statistic capture changed the native p-value: {identifier}")
            compared += 1
            exact += left == right
            max_error = max(max_error, abs(left - right))
    return suite, rows, metadata, len(data), dict(compared=compared, exact=exact, max_absolute_difference=max_error)


def _success(values):
    return [float(row["pvalue"]) for row in values if row["status"] == "ok"]


def _estimate(case, split, method, calibration, decisions, attempted, **extra):
    completed, rejected = len(decisions), int(np.count_nonzero(decisions))
    lower, upper = wilson(rejected, completed)
    return dict(case=case, split=split, method=method, calibration=calibration,
                attempted=attempted, completed=completed, rejected=rejected,
                rejection_rate=rejected / completed if completed else None,
                wilson_low=lower, wilson_high=upper,
                all_attempts_low=rejected / attempted,
                all_attempts_high=(rejected + attempted - completed) / attempted, **extra)


def summaries(suite, rows):
    grouped = defaultdict(list)
    for (mode, case, split, _, method), row in rows.items():
        grouped[mode, case, method, split].append(row)
    alpha = suite["alpha"]
    results = []
    for (mode, case, method, split), values in sorted(grouped.items()):
        if split == "reference":
            continue
        p = np.array(_success(values))
        timestamps = [float(row["wall_s"]) for row in values if row["status"] == "ok"]
        median = float(np.median(timestamps)) if timestamps else None
        kinds = [("oracle_crt" if mode == "oracle" else "native", p)]
        if mode == "native":
            refs = grouped[mode, case, method, "reference"]
            ref = _success(refs)
            if len(ref) == len(refs):
                kinds.append(("reference_rank", reference_ranks(ref, p)))
        for label, base in kinds:
            results.append(_estimate(case, split, method, label, base <= alpha, len(values),
                                     median_call_wall_s=median, raw_pzero=int(np.count_nonzero(p == 0))))
    return results


def factorial(suite, rows):
    alpha = suite["alpha"]
    cases = {case["id"]: case for case in suite["cases"] if case["source"] == "sawtooth"}
    n = suite["replicates"]["sawtooth"]["null"]
    for change, first, second in (
        ("category_without_quadratic", "neither", "category"),
        ("category_with_quadratic", "quadratic", "both"),
        ("quadratic_without_category", "neither", "quadratic"),
        ("quadratic_with_category", "category", "both"),
    ):
        first, second = f"sawtooth-{first}", f"sawtooth-{second}"
        for method in suite["methods"]["sawtooth"]:
            pair = []
            for rep in range(n):
                keys = [("native", name, "null", rep, method) for name in (first, second)]
                observed = [rows[key] for key in keys]
                if all(row["status"] == "ok" for row in observed):
                    pair.append([float(row["pvalue"]) <= alpha for row in observed])
            if not pair:
                continue
            base, changed = np.array(pair, dtype=int).T
            difference = changed - base
            rng = np.random.default_rng(seed_for("replay-paired", suite["seed"], change, method))
            draws = rng.integers(len(pair), size=(2000, len(pair)))
            lower, upper = np.quantile(difference[draws].mean(axis=1), [.025, .975])
            yield dict(change=change, method=method, base=cases[first]["id"], changed=cases[second]["id"],
                       paired=len(pair), base_rejects=int(base.sum()), changed_rejects=int(changed.sum()),
                       difference=float(difference.mean()), bootstrap_low=float(lower), bootstrap_high=float(upper))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    suite, rows, metadata, datasets, matched = load(args.manifest, args.raw)
    args.summary.mkdir(parents=True, exist_ok=False)
    write_table(args.summary / "metrics.csv", summaries(suite, rows))
    write_table(args.summary / "paired-factorial.csv", list(factorial(suite, rows)))
    failures = Counter((mode, method, row["detail"]) for (mode, _, _, _, method), row in rows.items() if row["status"] != "ok")
    counts = Counter((mode, row["status"]) for (mode, *_), row in rows.items())
    receipt = dict(datasets=datasets, native_pvalue_comparison=matched,
                   counts=[dict(mode=m, status=s, count=n) for (m, s), n in sorted(counts.items())],
                   failures=[dict(mode=m, method=t, detail=d, count=n) for (m, t, d), n in sorted(failures.items())],
                   shards=metadata)
    (args.summary / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
