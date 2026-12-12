"""Check the single-CPU contract and independently recompute cold cost summaries."""

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path


RESOURCE_FIELDS = ("wall_s", "cpu_s", "peak_rss_mib", "isolation_wall_s")
THREAD_SETTINGS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")


def _key(row):
    return row["case"], row["split"], row["alternative"], float(row["strength"]), row["method"]


def _percentile(samples, fraction):
    values = sorted(samples)
    index = (len(values) - 1) * fraction
    lower = int(index)
    upper = math.ceil(index)
    return values[lower] + (index - lower) * (values[upper] - values[lower])


def verify(raw, metrics):
    component_count = 0
    platforms = set()
    sidecars = sorted(raw.glob("part-*.json"))
    for sidecar in sidecars:
        metadata = json.loads(sidecar.read_text())
        recovery = metadata.get("recovery")
        components = [x["metadata"] for x in recovery["components"]] if recovery else [metadata]
        for run in components:
            component_count += 1
            platforms.add((run["host"], run["platform"]))
            if len(run["cpu_affinity"]) != 1:
                raise ValueError(f"Unexpected CPU placement in {sidecar}")
            if any(run["threads"][name] != "1" for name in THREAD_SETTINGS):
                raise ValueError(f"Non-serial numerical backend in {sidecar}")
            if metrics is not None and run["execution_mode"] != "cold_worker":
                raise ValueError(f"Expected cold-worker raw timings in {sidecar}")

    if not sidecars:
        raise ValueError("No benchmark sidecars to verify")
    if len(platforms) != 1:
        raise ValueError("Extension workload spans more than one host or platform")
    host, platform = platforms.pop()
    report = {
        "shards": len(sidecars), "execution_components": component_count,
        "logical_cpus": 1, "host": host, "platform": platform,
    }
    if metrics is None:
        return report

    raw_files = sorted(raw.glob("part-*.csv"))
    if {file.stem for file in raw_files} != {sidecar.stem for sidecar in sidecars}:
        raise ValueError("Cold raw files and sidecars differ")
    attempts = Counter()
    samples = defaultdict(list)
    for file in raw_files:
        with file.open(newline="") as stream:
            for row in csv.DictReader(stream):
                if row["split"] == "reference":
                    continue
                key = _key(row)
                attempts[key] += 1
                if row["status"] == "ok":
                    samples[key].append(row)
    if not attempts:
        raise ValueError("No cold evaluation calls to verify")

    checked = 0
    seen = set()
    with metrics.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["calibration"] != "nominal" or float(row["alpha"]) != .05:
                continue
            key = _key(row)
            if key not in attempts or key in seen:
                raise ValueError(f"Unexpected or duplicate cold timing group {key}")
            if row["execution_mode"] != "cold_worker":
                raise ValueError(f"Expected a cold-worker resource summary for {key}")
            seen.add(key)
            completed = samples.get(key, [])
            if attempts[key] != int(row["attempted"]) or len(completed) != int(row["completed"]):
                raise ValueError(f"Cold timing denominator differs for {key}")
            for field in RESOURCE_FIELDS:
                values = [float(call[field]) for call in completed]
                if any(not math.isfinite(value) or value < 0 for value in values):
                    raise ValueError(f"Invalid raw resource field {field} for {key}")
                for percentile, fraction in (("p50", .50), ("p95", .95)):
                    reported = row[f"{percentile}_{field}"]
                    if values:
                        expected = _percentile(values, fraction)
                        if not math.isclose(float(reported), expected, rel_tol=1e-9, abs_tol=1e-9):
                            raise ValueError(f"Wrong {percentile}_{field} for {key}")
                        checked += 1
                    elif reported:
                        raise ValueError(f"Cost summary present without successful calls for {key}")
    if seen != attempts.keys():
        raise ValueError(f"Missing cold timing groups: {sorted(attempts.keys() - seen)}")
    return dict(report, resource_groups_verified=len(seen), resource_quantiles_verified=checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--metrics", type=Path)
    args = parser.parse_args()
    result = verify(args.raw, args.metrics)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
