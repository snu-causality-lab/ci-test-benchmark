"""Rebuild development choices, paired target contrasts and throughput from frozen CPU runs."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.runner import data_digest, seed_for, variants
from extension import budget_scale as bench
from extension import summarize_sensitivity as stats


PLAN = bench.PLAN
RULE = PLAN["selection"]
SCALE = PLAN["scale"]
check = bench.check


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_blocks(folder, schedule, mode, record):
    files = sorted(folder.glob("*.json"))
    check([f.name for f in files] == [f"{i:04d}.json" for i in range(len(schedule))]
          and not list(folder.glob("*.partial")), f"incomplete {mode} archive")
    ordered = sha256()
    for i, path in enumerate(files):
        ordered.update(bytes.fromhex(digest(path)))
        block = json.loads(path.read_bytes())
        check(block["mode"] == mode and block["index"] == i and block["source"] == record["source"]
              and block["task"] == list(schedule[i]), f"mixed provenance in {mode} block {i}")
        for key in ("python", "versions"):
            check(record.setdefault(key, block[key]) == block[key], "inconsistent backend versions")
        record["hosts"][mode][block["host"]] += 1
        yield schedule[i], block
    record[mode + "_ordered_sha256"] = ordered.hexdigest()


def validate_call(row):
    check(all(np.isfinite(row[k]) and row[k] >= 0 for k in ("cpu_s", "wall_s")), "invalid cost")
    if row["status"] == "ok":
        check(0 <= row["p"] <= 1, "invalid p-value")
    else:
        check(row["status"] == "error" and row["error"] and "p" not in row, "invalid failure")


def grid_data(folder, record):
    cells, failures, hashes = defaultdict(list), Counter(), set()
    settings = {(m, v) for m, vals in PLAN["grid"].items() for v in vals}
    for task, block in read_blocks(folder, bench.tasks(), "grid", record):
        case, split, alt, strength, start = task
        check(len(block["rows"]) == PLAN["block"], "wrong block length")
        for rep, item in enumerate(block["rows"], start):
            data, _ = bench.dataset(case, split, alt, strength, rep)
            checksum = data_digest(*data)
            check(item["rep"] == rep and item["data_sha256"] == checksum and checksum not in hashes,
                  "non-unique or different grid input")
            hashes.add(checksum)
            rows = item["results"]
            check(len(rows) == len(settings) and {(r["method"], r["setting"]) for r in rows} == settings,
                  "unpaired or repeated candidate")
            for r in rows:
                validate_call(r)
                if r["status"] != "ok":
                    failures[f'{r["method"]}/{r["setting"]}/{r["error"]}'] += 1
                cells[case["family"], r["method"], r["setting"], split, alt].append(r)
    record.update(grid_draws=len(hashes), grid_calls=sum(map(len, cells.values())),
                  grid_failures=sum(failures.values()), grid_errors=failures)
    return cells


def development_blocks(cells, method, values):
    # The budget is replayed from recorded call costs. Calibration is excluded from selection.
    blocks = {}
    for case in PLAN["development"]:
        for split, alt, _ in variants(case):
            if split == "reference":
                continue
            for value in values:
                rows = cells[case["family"], method, value, split, alt]
                check(len(rows) == PLAN["replicates"][split], "missing development records")
                blocks[case["family"], value, alt] = (
                    np.asarray([r.get("p", np.nan) for r in rows]).reshape(RULE["rounds"], -1),
                    np.asarray([r["cpu_s"] for r in rows]).reshape(RULE["rounds"], -1))
    return blocks


def within_band(size):
    lo, hi = RULE["native_size_band"]
    return size is not None and lo <= size <= hi


def select(blocks, values, seconds):
    """Select by nominal development power only, never by an evaluation result."""
    cumulative = np.cumsum(sum(cpu.sum(axis=1) for _, cpu in blocks.values()))
    rounds = len(cumulative) if seconds is None else int(np.searchsorted(cumulative, seconds, side="right"))
    scored = []
    for v in values:
        sizes, power_counts = [], []
        complete = rounds > 0
        for (_, value, alt), (p, _) in blocks.items():
            if v != value:
                continue
            sample = p[:rounds]
            complete &= bool(np.isfinite(sample).all())
            if sample.size and alt == "null":
                sizes.append(float(np.mean(sample <= PLAN["alpha"])))
            elif sample.size:
                power_counts.append((int(np.sum(sample <= PLAN["alpha"])), sample.size))
        # All alternatives have the same denominator. Sum integers first so
        # exact ties cannot change with floating-point summation order.
        check(len({n for _, n in power_counts}) <= 1, "unequal alternative counts")
        valid = complete and rounds >= RULE["minimum_rounds"] and all(map(within_band, sizes))
        scored.append(dict(setting=v, rounds=rounds, complete=complete, eligible=valid,
                           min_size=min(sizes) if complete else None, max_size=max(sizes) if complete else None,
                           power=(sum(h for h, _ in power_counts) / sum(n for _, n in power_counts)
                                  if complete else None)))
    eligible = [r for r in scored if r["eligible"]]
    choice = max(eligible, key=lambda r: r["power"])["setting"] if eligible else values[0]
    return choice, [dict(r, selected=r["setting"] == choice, fallback=not eligible,
                         cpu_used=cumulative[rounds - 1] if rounds else 0.,
                         cpu_full=cumulative[-1]) for r in scored]


def train(cells):
    table, choices = [], defaultdict(dict)
    for method, values in PLAN["grid"].items():
        blocks = development_blocks(cells, method, values)
        choices[method]["default"] = values[0]
        if method in PLAN["paper_features"]:
            choices[method]["paper_features"] = PLAN["paper_features"][method]
        for seconds in [*RULE["cpu_seconds"], None]:
            name = "full" if seconds is None else f"cpu_{seconds}s"
            choice, scores = select(blocks, values, seconds)
            choices[method][name] = choice
            table.extend(dict(method=method, policy=name, seconds=seconds, **s) for s in scores)
    return table, choices


def bootstrap(key, split, alt):
    rng = np.random.default_rng(seed_for("bootstrap", PLAN["seed"], key, split, alt))
    n = PLAN["replicates"][split]
    return rng.integers(n, size=(PLAN["paired_bootstrap"], n))


def rates(cells):
    check(PLAN["alpha"] == stats.PLAN["alpha"], "incompatible paired estimator")
    estimates, table = {}, []
    for case in PLAN["development"] + PLAN["evaluation"]:
        key = case["family"]
        draws = {(s, a): bootstrap(key, s, a) for s, a, _ in variants(case)}
        for method, values in PLAN["grid"].items():
            for v in values:
                ref = np.array([r.get("p", np.nan) for r in cells[key, method, v, "reference", "null"]])
                ok = int(np.isfinite(ref).sum())
                cuts = stats.critical(ref, draws["reference", "null"]) if ok == len(ref) else None
                for split, alt, strength in variants(case):
                    rows = cells[key, method, v, split, alt]
                    p = np.array([r.get("p", np.nan) for r in rows])
                    good = [r["wall_s"] for r in rows if r["status"] == "ok"]
                    meta = dict(stage="development" if case in PLAN["development"] else "evaluation",
                                case=key, method=method, setting=v, split=split, alternative=alt, strength=strength,
                                reference_ok=ok, wall_median_ms=1000*np.median(good) if good else None,
                                cpu_s=sum(r["cpu_s"] for r in rows), warnings=sum(bool(r["warnings"]) for r in rows))
                    for mode in ("native", "matched"):
                        if mode == "matched" and split == "reference":
                            continue
                        if mode == "matched" and cuts is None:
                            table.append(dict(meta, mode=mode, attempted=len(rows), completed=len(good)))
                            continue
                        args = () if mode == "native" else (ref, cuts)
                        result = stats.estimates(p, draws[split, alt], *args)
                        if split != "reference":
                            estimates[key, method, v, alt, mode] = result
                        table.append(dict(meta, mode=mode, **result[0]))
    return table, estimates


def hindsight(estimates, case, method, alt, values):
    """Optimistic target-specific comparison. Missing or off-size candidates cannot win."""
    eligible = {}
    for v in values:
        null = estimates[case, method, v, "null", "native"]
        power = estimates[case, method, v, alt, "native"]
        if null[2] is not None and power[2] is not None and within_band(null[0]["rate"]):
            eligible[v] = power[0]["rate"]
    return max(eligible, key=eligible.get) if eligible else None


def contrasts(estimates, choices):
    rows = []
    for case in PLAN["evaluation"]:
        key = case["family"]
        for method, values in PLAN["grid"].items():
            for alt, strength in case["alternatives"]:
                best = hindsight(estimates, key, method, alt, values)
                for policy, v in dict(choices[method], hindsight=best).items():
                    for mode in ("native", "matched"):
                        meta = dict(case=key, alternative=alt, strength=strength, method=method, policy=policy,
                                    setting=v, mode=mode)
                        if v is None:
                            rows.append(dict(meta, status="no_eligible_hindsight_setting"))
                            continue
                        null = estimates.get((key, method, v, "null", mode))
                        power = estimates.get((key, method, v, alt, mode))
                        base = estimates.get((key, method, values[0], alt, mode))
                        if null is None or power is None:
                            rows.append(dict(meta, status="missing_reference"))
                            continue
                        pair = (stats.contrast(power, base) if base is not None
                                else dict(status="missing_default_reference"))
                        # Hindsight selection already uses these target draws.
                        if policy == "hindsight":
                            pair.pop("lo", None)
                            pair.pop("hi", None)
                        rows.append(dict(meta, size=null[0]["rate"], power=power[0]["rate"],
                                         size_complete=null[2] is not None,
                                         size_in_band=within_band(null[0]["rate"]), **pair))
    return rows


def compare_batches(baseline, current):
    check(len(baseline) == len(current), "unpaired throughput calls")
    for x, y in zip(baseline, current, strict=True):
        check(x["status"] == y["status"], "worker count changed completion")
        if x["status"] == "ok":
            check(abs(x["p"] - y["p"]) <= 1e-12 and (x["p"] <= PLAN["alpha"]) == (y["p"] <= PLAN["alpha"]),
                  "worker count changed p-value or decision")
        else:
            check(x["error"] == y["error"], "worker count changed error")


def throughput(folder, record):
    batches, results = [], []
    for (n, method), block in read_blocks(folder, bench.scale_tasks(), "scale", record):
        meta = dict(method=method, n=n, host=block["host"], processor=block["processor"])
        group = defaultdict(list)
        expected = [(i, w) for i in range(SCALE["repeats"])
                    for w in (SCALE["workers"][i:] + SCALE["workers"][:i])]
        check([(r["repeat"], r["count"]) for r in block["rows"]] == expected, "missing scale batch")
        for i in range(SCALE["repeats"]):
            hashes = [data_digest(*bench.scale_input(n, i, rep)[0]) for rep in range(SCALE["calls"])]
            calls, measures = {}, {}
            for row in (r for r in block["rows"] if r["repeat"] == i):
                workers, sec, w = row["workers"], row["wall_s"], row["count"]
                check(row["data_sha256"] == hashes and np.isfinite(sec) and sec > 0, "invalid batch")
                check(len(workers) == len({worker["cpu"] for worker in workers}) == w, "unbound worker")
                jobs = sorted((j for worker in workers for j in worker["rows"]), key=lambda x: x["rep"])
                check([r["rep"] for r in jobs] == list(range(SCALE["calls"])), "missing calls")
                for job in jobs:
                    validate_call(job)
                calls[w] = jobs
                complete = sum(r["status"] == "ok" for r in jobs)
                measures[w] = dict(meta, repeat=i, workers=w, attempted=len(jobs), completed=complete,
                                   batch_seconds=sec, cpu_seconds=sum(j["cpu_s"] for j in jobs),
                                   completed_per_second=complete / sec,
                                   max_worker_mib=max(worker["peak_mib"] for worker in workers))
            for w, metrics in measures.items():
                compare_batches(calls[1], calls[w])
                metrics["speedup"] = measures[1]["batch_seconds"] / metrics["batch_seconds"]
                batches.append(metrics)
                group[w].append(metrics)
        for w, data in sorted(group.items()):
            results.append(dict(meta, workers=w, scheduled=sum(r["attempted"] for r in data),
                                completed=sum(r["completed"] for r in data),
                                median_completed_per_second=np.median([r["completed_per_second"] for r in data]),
                                median_speedup=np.median([r["speedup"] for r in data]),
                                max_worker_mib=max(r["max_worker_mib"] for r in data)))
    record["scale_calls"] = sum(r["scheduled"] for r in results)
    record["scale_failures"] = sum(r["scheduled"] - r["completed"] for r in results)
    return batches, results


def summarize(grid, scale, destination):
    check(not destination.exists(), "provide a fresh output directory")
    record = dict(source=bench.sources(), analysis={path.name: digest(path) for path in
                  [Path(__file__), Path(stats.__file__)]}, hosts={"grid": Counter(), "scale": Counter()})
    cells = grid_data(grid, record)
    selection, choices = train(cells)
    measurements, estimates = rates(cells)
    comparison = contrasts(estimates, choices)
    batches, summary = throughput(scale, record)
    destination.mkdir(parents=True)
    for name, rows in (("selection", selection), ("rates", measurements), ("comparison", comparison),
                       ("batches", batches), ("throughput", summary)):
        stats.write(destination / f"{name}.csv", rows)
    record["tables"] = {p.name: digest(p) for p in sorted(destination.glob("*.csv"))}
    (destination / "summary.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(record["grid_calls"], record["grid_failures"], record["scale_calls"], record["scale_failures"])
