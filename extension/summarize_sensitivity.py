"""Verify every sensitivity block, then compute paired, two-stage uncertainty."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import reference_ranks
from ci_benchmark.runner import data_digest, seed_for, variants
from extension.sensitivity import MANIFEST, PLAN, dataset, schedule, settings, source_id


def require(condition, description):
    if not condition:
        raise ValueError(description)


def write(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x", newline="") as out:
        writer = csv.DictWriter(out, fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(float(v), 9) if isinstance(v, (float, np.floating)) else v
                             for k, v in row.items()})


def load(root):
    tasks = schedule()
    files = {p.name for p in root.glob("*.json")}
    require(files == {f"{i:04d}.json" for i in range(len(tasks))} and not list(root.glob("*.partial")),
            "missing or unexpected blocks")
    source, digest, versions = source_id(), sha256(), None
    cells, inputs, problems, resources = defaultdict(list), {}, Counter(), []
    for i, (case, split, alt, strength, start, group) in enumerate(tasks):
        raw = (root / f"{i:04d}.json").read_bytes()
        record = json.loads(raw)
        digest.update(sha256(raw).digest())
        if versions is None:
            versions = record["versions"]
        require(record["index"] == i and record["source"] == source and record["versions"] == versions
                and record["task"] == [case["id"], split, alt, strength, start, group], "mixed provenance")
        configs = {k for k in settings(case) if (k == ("kci", "gp")) == (group == "gp")}
        require(len(record["rows"]) == PLAN["block"], "incomplete block")
        resources.append((case["id"], group, record["peak_mib"]))
        for rep, row in enumerate(record["rows"], start):
            key = case["id"], split, alt, rep
            if key not in inputs:
                data, _ = dataset(case, split, alt, strength, rep)
                inputs[key] = data_digest(*data)
            require(inputs[key] == row["data_sha256"] and row["rep"] == rep, "unpaired inputs")
            results = row["results"]
            require(len(results) == len(configs) and {(c["method"], c["setting"]) for c in results} == configs,
                    "incomplete configuration panel")
            for r in results:
                require(all(np.isfinite(r[k]) and r[k] >= 0 for k in ("wall_s", "cpu_s")), "invalid timing")
                if r["status"] == "ok":
                    require(0 <= r["p"] <= 1, "invalid p-value")
                else:
                    require(r["status"] == "error" and "p" not in r, "unknown status")
                    problems[(r["method"], str(r["setting"]), r["error"])] += 1
                cells[case["id"], r["method"], r["setting"], split, alt].append(r)
    require(len(set(inputs.values())) == len(inputs), "duplicate full input across tasks")
    receipt = dict(source_sha256=source, manifest_sha256=sha256(MANIFEST.read_bytes()).hexdigest(),
                   ordered_block_digests_sha256=digest.hexdigest(), versions=versions, blocks=len(tasks),
                   dataset_views=len(inputs), attempted=sum(map(len, cells.values())),
                   failures={"/".join(k): v for k, v in problems.items()}, failed=sum(problems.values()),
                   max_worker_rss_mib={g: max(x for _, group, x in resources if group == g)
                                       for g in ("gp", "grid")})
    return cells, receipt


def resampling(case, split, alt):
    # Reuse indices across settings and nested sample sizes. Each stream has independent draws.
    rng = np.random.default_rng(seed_for("bootstrap", PLAN["seed"], case["source"], split, alt))
    n = PLAN["replicates"][split]
    return rng.integers(n, size=(PLAN["bootstrap"], n))


def critical(reference, sampled):
    """Strict p < kth reference value is equivalent to the conservative finite rank rule."""
    k = int(PLAN["alpha"] * (len(reference) + 1))
    require(1 <= k <= len(reference), "unattainable cutoff")
    return np.partition(reference[sampled], k - 1, axis=1)[:, k - 1]


def estimates(p, idx, reference=None, cutoffs=None):
    complete = np.isfinite(p)
    if reference is None:
        reject = p <= PLAN["alpha"]
        boot = reject[idx]
    else:
        require(np.isfinite(reference).all(), "incomplete calibration stream")
        reject = reference_ranks(reference, p) <= PLAN["alpha"]
        boot = p[idx] < cutoffs[:, None]
    completed, count = int(complete.sum()), int((reject & complete).sum())
    size = len(p)
    stat = dict(attempted=size, completed=completed, rejected=count,
                rate=count / completed if completed else None, all_low=count / size,
                all_high=(count + size - completed) / size)
    if completed == size:
        samples = boot.mean(axis=1)
        stat["lo"], stat["hi"] = np.quantile(samples, [.025, .975])
    else:
        samples = None
    return stat, reject, samples


def contrast(left, right):
    a, x, boot_a = left
    b, y, boot_b = right
    if boot_a is None or boot_b is None:
        return dict(status="incomplete")
    lo, hi = np.quantile(boot_a - boot_b, [.025, .975])
    return dict(status="ok", paired=len(x), difference=a["rate"] - b["rate"], lo=lo, hi=hi,
                left_only=int((x & ~y).sum()), right_only=int((~x & y).sum()))


def vector(cells, name, method, setting, split, alt):
    rows = cells[name, method, setting, split, alt]
    require(len(rows) == PLAN["replicates"][split], "incomplete setting")
    return np.array([r.get("p", np.nan) for r in rows], dtype=float)


def calculate(cells):
    rates, comparisons, outputs, catalog = [], [], {}, []
    for case in PLAN["cases"]:
        source, name = PLAN["sources"][case["source"]], case["id"]
        ref_draw = resampling(case, "reference", "null")
        draws = {(s, alt): resampling(case, s, alt) for s, alt, _ in variants(source) if s != "reference"}
        for method, value in settings(case):
            base = PLAN["baseline"][method]
            meta = dict(case=name, n=case["n"], dz=source["dz"], method=method, setting=value,
                        baseline=int(base == value))
            ref = vector(cells, name, method, value, "reference", "null")
            good = np.isfinite(ref).all()
            cut = critical(ref, ref_draw) if good else None
            all_rows = [r for s, alt, _ in variants(source) for r in cells[name, method, value, s, alt]]
            warm = [r for i, r in enumerate(all_rows) if i % PLAN["block"] and r["status"] == "ok"]
            notes = Counter(t for r in all_rows for t in r["warnings"])
            catalog.append(dict(meta, scheduled=len(all_rows), completed=sum(r["status"] == "ok" for r in all_rows),
                                reference_ok=int(np.isfinite(ref).sum()), warm_calls=len(warm),
                                median_ms=1000 * np.median([r["wall_s"] for r in warm]) if warm else None,
                                median_cpu_ms=1000 * np.median([r["cpu_s"] for r in warm]) if warm else None,
                                warnings=" ".join(f"{k}={v}" for k, v in sorted(notes.items()))))
            for (split, alt), idx in draws.items():
                p = vector(cells, name, method, value, split, alt)
                for mode in ("native", "matched"):
                    key = name, method, value, alt, mode
                    if mode == "matched" and not good:
                        rates.append(dict(meta, outcome=alt, mode=mode, status="missing_reference",
                                          attempted=len(p), completed=int(np.isfinite(p).sum())))
                        continue
                    obs = estimates(p, idx) if mode == "native" else estimates(p, idx, ref, cut)
                    outputs[key] = obs
                    rates.append(dict(meta, outcome=alt, mode=mode, status="ok" if obs[2] is not None
                                      else "incomplete", **obs[0]))
        for method, value in settings(case):
            base = PLAN["baseline"][method]
            if value == base:
                continue
            for _, alt in draws:
                for mode in ("native", "matched"):
                    a, b = [(name, method, v, alt, mode) for v in (value, base)]
                    diff = contrast(outputs[a], outputs[b]) if a in outputs and b in outputs else dict(status="incomplete")
                    comparisons.append(dict(case=name, method=method, setting=value, reference=base,
                                            outcome=alt, mode=mode, **diff))
    return rates, comparisons, outputs, catalog


def boundary(cells, outputs):
    rows, diffs = [], []
    before, after = "copula-199-7", "copula-200-7"
    for name, rule in [(before, "fixed_12"), (after, "fixed_07")]:
        for split, alt, _ in variants(PLAN["sources"]["copula7"]):
            emp, fixed = [vector(cells, name, "kci", v, split, alt) for v in ("empirical", rule)]
            require(np.isfinite(emp).all() and np.isfinite(fixed).all(), "incomplete boundary check")
            diffs.extend(abs(emp - fixed))
            require(np.array_equal(emp <= PLAN["alpha"], fixed <= PLAN["alpha"]), "width rule mismatch")
    for alt in ("null", "directional", "sign_switch"):
        for mode in ("native", "matched"):
            def outcome(name, setting):
                return outputs[name, "kci", setting, alt, mode]

            pairs = [
                ("native_rule_200_minus_199", (after, "empirical"), (before, "empirical")),
                ("add_row_width_12", (after, "fixed_12"), (before, "fixed_12")),
                ("add_row_width_07", (after, "fixed_07"), (before, "fixed_07")),
                ("change_width_at_200", (after, "fixed_07"), (after, "fixed_12")),
                ("change_width_at_199", (before, "fixed_07"), (before, "fixed_12")),
            ]
            for label, a, b in pairs:
                left, right = outcome(*a), outcome(*b)
                rows.append(dict(outcome=alt, mode=mode, comparison=label, left=left[0]["rate"],
                                 right=right[0]["rate"], **contrast(left, right)))
    return rows, dict(boundary_paired_pvalues=len(diffs), max_abs_boundary_difference=float(max(diffs)))


def primary_comparisons(outputs):
    name = PLAN["primary"]["case"]
    for alt in ("null", PLAN["primary"]["alternative"]):
        for mode in ("native", "matched"):
            for kci in ("empirical", "median", "gp"):
                for features in (25, 100):
                    a, b = (name, "kci", kci, alt, mode), (name, "rcot", features, alt, mode)
                    delta = contrast(outputs[a], outputs[b]) if a in outputs and b in outputs else dict(status="incomplete")
                    yield dict(case=name, outcome=alt, mode=mode, kci=kci, rcot=features, **delta)


def summarize(root, target):
    cells, receipt = load(root)
    rates, comparisons, outputs, catalog = calculate(cells)
    steps, checks = boundary(cells, outputs)
    receipt.update(checks)
    target.mkdir(parents=True, exist_ok=False)
    tables = {"rates": rates, "paired": comparisons, "boundary": steps,
              "kci-rcot": list(primary_comparisons(outputs)), "resources": catalog}
    receipt["tables"] = {}
    for name, rows in tables.items():
        path = target / (name + ".csv")
        write(path, rows)
        receipt["tables"][path.name] = sha256(path.read_bytes()).hexdigest()
    (target / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    summarize(args.root, args.target)
