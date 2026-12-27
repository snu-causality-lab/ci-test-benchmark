"""Run a trusted Python conditional independence test against the v2 comparison panels."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
from importlib import import_module
import json
import multiprocessing as mp
import os
from pathlib import Path
import platform
from time import perf_counter, process_time
import warnings

import numpy as np

from ci_benchmark.bootstrap import bootstrap_rates
from ci_benchmark.methods import METHODS, run
from ci_benchmark.metrics import reference_ranks, write_table
from ci_benchmark.runner import data_digest, installed_versions, peak_rss_mib, seed_for
from extension.challenge import FIELDS, MANIFEST, PLAN, SPLITS, check, draw, panel, penguins, source_id


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def load(entry):
    module, colon, name = entry.partition(":")
    check(colon and name.isidentifier() and all(p.isidentifier() for p in module.split(".")),
          "Supply an importable module:function")
    source = import_module(module)
    test = getattr(source, name)
    check(callable(test), "The entry must be callable")
    return test, digest(source.__file__)


def invoke(test, x, y, z, rng, types):
    p = test(x, y, z, rng=rng, column_types=types)
    check(np.ndim(p) == 0 and np.asarray(p).dtype.kind in "fiu" and 0 <= float(p) <= 1,
          "Expected a finite real scalar p-value in [0, 1]")
    return float(p)


def validate(entry, case_ids):
    test, checksum = load(entry)
    for i in case_ids:
        case = PLAN["cases"][i]
        pool = penguins() if panel(case[0]) == "mixed" else None
        x, y, z, types = draw(case, "null", 0, pool, seed=seed_for("adapter-check", i))
        h = data_digest(x, y, z)
        values = []
        for _ in range(2):
            values.append(invoke(test, x, y, z, np.random.default_rng(71), types))
            check(h == data_digest(x, y, z), "Test mutated its inputs")
        check(abs(values[0] - values[1]) <= 1e-12, "Same-seed check failed")
    return checksum


def design(entry, case_ids, baselines, full):
    check(case_ids and len(set(case_ids)) == len(case_ids), "Select distinct case indices")
    schedule = {}
    for i in case_ids:
        check(0 <= i < len(PLAN["cases"]), "Unknown case index")
        methods = PLAN["panels"][panel(PLAN["cases"][i][0])]
        roster = baselines or methods[:1]
        check(set(roster) <= set(methods) and len(set(roster)) == len(roster),
              f"Choose distinct baselines for case {i} from {methods}")
        schedule[str(i)] = [*roster, entry]
    return dict(entry=entry, schedule=schedule, full=full,
                seed=PLAN["seed"] if full else seed_for("demonstration", PLAN["seed"]),
                reference=PLAN["reference"] if full else PLAN["block"],
                evaluation=PLAN["evaluation"] if full else PLAN["block"],
                bootstrap=PLAN["bootstrap"] if full else 200)


def worker(spec, i, method):
    if hasattr(os, "sched_setaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    plugin = method == spec["entry"]
    if plugin:
        test, checksum = load(method)
        check(checksum == spec["plugin_sha256"], "Test module changed after validation")
    family, n, d = case = PLAN["cases"][i]
    scope = panel(family)
    pool = penguins() if scope == "mixed" else None
    rows = []
    for split in SPLITS:
        for rep in range(spec["reference" if split == "reference" else "evaluation"]):
            x, y, z, types = draw(case, split, rep, pool, seed=spec["seed"])
            h = data_digest(x, y, z)
            rng = np.random.default_rng(seed_for(spec["seed"], method, family, n, split, rep))
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                t0, t1 = perf_counter(), process_time()
                try:
                    if plugin:
                        p = invoke(test, x, y, z, rng, types)
                    else:
                        kwargs = {"column_types": types} if METHODS[method].multitype else {}
                        p = run(method, x, y, z, rng, **kwargs)
                    status = "ok"
                except ImportError:
                    raise
                except Exception as exc:
                    status, p = type(exc).__name__, None
                wall, cpu = perf_counter() - t0, process_time() - t1
            check(data_digest(x, y, z) == h, "Test mutated its inputs")
            rows.append((i, family, n, d, scope, split, rep, method, h, status, p,
                              wall, cpu, peak_rss_mib(), len(notices)))
    return rows


def read_trials(source, spec):
    data = {}
    paired = {}
    with source.open(newline="") as f:
        reader = csv.DictReader(f)
        check(reader.fieldnames == list(FIELDS), "Trial schema changed")
        for row in reader:
            i, m, split, rep = (row[k] for k in ("case", "method", "split", "rep"))
            check(i in spec["schedule"] and m in spec["schedule"][i] and split in SPLITS, "Unscheduled trial")
            count = spec["reference" if split == "reference" else "evaluation"]
            key = i, m, split, int(rep)
            check(0 <= int(rep) < count and key not in data, "Duplicate or out-of-range trial")
            family, n, d = PLAN["cases"][int(i)]
            check((row["family"], int(row["n"]), int(row["dz"]), row["panel"]) == (family, n, d, panel(family)),
                  "Case metadata mismatch")
            h = row["data_sha256"]
            check(h and paired.setdefault((i, split, int(rep)), h) == h, "Mismatched observations")
            check((row["status"] == "ok" and row["p"] and 0 <= float(row["p"]) <= 1)
                  or (row["status"] not in {"", "ok"} and not row["p"]), "Invalid result")
            data[key] = row
    per_method = spec["reference"] + (len(SPLITS) - 1) * spec["evaluation"]
    check(len(data) == per_method * sum(map(len, spec["schedule"].values())), "Missing trials")
    check(len(set(paired.values())) == len(paired), "Repeated datasets across splits or replicates")
    return data


def paired_rates(ref, values, alpha, rng, repeats):
    """Recompute each cutoff using the same resampled reference indices across tests."""
    complete = np.isfinite(values).all(0)
    valid_ref = np.isfinite(ref).all(0)
    native = values <= alpha
    ranks = np.column_stack([reference_ranks(r, v) for r, v in zip(ref.T, values.T, strict=True)])
    ids = rng.integers(len(values), size=(repeats, len(values)))
    draws = native[ids].mean(1)
    matched = bootstrap_rates(ref, values, rng, repeats, alpha)
    for j, col in enumerate(values.T):
        ok = np.isfinite(col)
        result = {}
        for name, rejected, samples, eligible in (
            ("native", native, draws, np.ones_like(complete)),
            ("calibrated", ranks <= alpha, matched, valid_ref),
        ):
            enabled = eligible[j]
            count = np.count_nonzero(rejected[ok, j])
            result[name] = count / int(ok.sum()) if enabled and ok.any() else None
            result[name + "_min"] = count / len(col) if enabled else None
            result[name + "_max"] = (count + int((~ok).sum())) / len(col) if enabled else None
            diff = lo = hi = None
            if j and complete[j] and complete[0] and enabled and eligible[0]:
                diff = result[name] - rejected[:, 0].mean()
                lo, hi = np.quantile(samples[:, j] - samples[:, 0], [.025, .975])
            result.update({f"{name}_diff": diff, f"{name}_lo": lo, f"{name}_hi": hi})
        yield result


def compare(data, spec):
    for i, methods in spec["schedule"].items():
        family, n, d = PLAN["cases"][int(i)]

        def matrix(split, size):
            return np.array([[float(data[i, m, split, j]["p"] or "nan") for m in methods] for j in range(size)])

        ref = matrix("reference", spec["reference"])
        for split in SPLITS[1:]:
            values = matrix(split, spec["evaluation"])
            rng = np.random.default_rng(seed_for("paired", spec["seed"], i, split))
            stats = paired_rates(ref, values, PLAN["alpha"], rng, spec["bootstrap"])
            for j, (method, rates) in enumerate(zip(methods, stats, strict=True)):
                rows = [data[i, method, split, k] for k in range(len(values))]
                yield dict(case=i, family=family, n=n, dz=d, split=split, method=method, baseline=methods[0],
                           reference_ok=int(np.isfinite(ref[:, j]).sum()), reference_total=len(ref),
                           completed=int(np.isfinite(values[:, j]).sum()), scheduled=len(values), **rates,
                           wall_ms=1000 * np.median([float(r["wall_s"]) for r in rows]),
                           cpu_ms=1000 * np.median([float(r["cpu_s"]) for r in rows]),
                           peak_mib=max(float(r["peak_mib"]) for r in rows),
                           warnings=sum(int(r["warnings"]) for r in rows))


def markdown(rows, spec):
    def percent(x):
        return "—" if x is None else f"{100*x:.1f}%"

    def delta(row, mode):
        if row[mode + "_diff"] is None:
            return "—"
        x, a, b = (row[mode + suffix] * 100 for suffix in ("_diff", "_lo", "_hi"))
        return f"{x:+.1f} [{a:+.1f}, {b:+.1f}]"

    title = "Full selected cases" if spec["full"] else "Demonstration only. Use the full run for inference."
    lines = ["# Paired conditional independence tests", "", title, "",
             "At nominal 5%, null rows show Type I error and other rows show power among valid calls. "
             "Differences from each case’s first method are in percentage points with paired 95% bootstrap intervals. "
             "A dash indicates the baseline or unavailable evidence. Check both null rates before comparing power.", "",
             "Time is median elapsed milliseconds per evaluation call. Memory is the worker’s peak RSS in MiB.", "",
             "| Case | Split | Method | Reference | Evaluation | Native | Difference | Calibrated | Difference | ms | MiB |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        lines.append(f"| {r['family']} n={r['n']} d={r['dz']} | {r['split']} | `{r['method']}` | "
                     f"{r['reference_ok']}/{r['reference_total']} | {r['completed']}/{r['scheduled']} | "
                     f"{percent(r['native'])} | {delta(r, 'native')} | {percent(r['calibrated'])} | "
                     f"{delta(r, 'calibrated')} | {r['wall_ms']:.2f} | {r['peak_mib']:.1f} |")
    lines += ["", "[Bounds, CPU time and warnings](comparison.csv) · [Trial records](trials.csv) · [Run inputs](run.json)"]
    return "\n".join(lines) + "\n"


def execute(entry, case_ids, baselines, full, output):
    spec = design(entry, case_ids, baselines, full)
    check(not output.exists(), "Choose a fresh output directory")
    spec.update(plugin_sha256=validate(entry, case_ids), manifest_sha256=digest(MANIFEST),
                benchmark_sha256=source_id(), driver_sha256=digest(__file__),
                packages=installed_versions(), python=platform.python_version(), system=platform.system(),
                machine=platform.machine(), threads={k: os.environ.get(k) for k in
                                                    ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")})
    output.mkdir(parents=True)
    path = output / "trials.csv"
    with path.open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for i, methods in spec["schedule"].items():
            for method in methods:
                with ProcessPoolExecutor(max_workers=1, mp_context=mp.get_context("spawn")) as process:
                    writer.writerows(process.submit(worker, spec, int(i), method).result())
    rows = list(compare(read_trials(path, spec), spec))
    write_table(output / "comparison.csv", rows)
    (output / "README.md").write_text(markdown(rows, spec), encoding="utf-8")
    spec["files"] = {name: digest(output / name) for name in ("trials.csv", "comparison.csv", "README.md")}
    (output / "run.json").write_text(json.dumps(spec, indent=2) + "\n")
    print(output / "README.md")


def replay(output, report=False):
    spec = json.loads((output / "run.json").read_text())
    for name in ("trials.csv", "comparison.csv", "README.md"):
        check(digest(output / name) == spec["files"][name], f"Changed file {name}")
    if report:
        print((output / "README.md").read_text(encoding="utf-8"))
        return
    check(spec["manifest_sha256"] == digest(MANIFEST) and spec["driver_sha256"] == digest(__file__)
          and spec["benchmark_sha256"] == source_id(), "Use the same benchmark revision")
    rows = list(compare(read_trials(output / "trials.csv", spec), spec))
    with (output / "comparison.csv").open(newline="") as f:
        expected = [{k: "" if v is None else str(v) for k, v in row.items()} for row in rows]
        check(list(csv.DictReader(f)) == expected, "Comparison did not reproduce")
    check((output / "README.md").read_text(encoding="utf-8") == markdown(rows, spec), "Report did not reproduce")
    print(f"Verified {len(rows)} rows and paired intervals from saved trials.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "run"):
        cmd = sub.add_parser(name)
        cmd.add_argument("entry", help="Import a trusted module:function")
        cmd.add_argument("--cases", nargs="+", type=int, default=[0], help="Zero-based indices in challenge-v2")
        if name == "run":
            cmd.add_argument("output", type=Path)
            cmd.add_argument("--baseline", nargs="+", help="Baseline IDs, first is the reference for contrasts")
            cmd.add_argument("--full", action="store_true", help="Use the registered draws instead of demo draws")
    for name in ("compare", "report"):
        sub.add_parser(name).add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "validate":
        design(args.entry, args.cases, None, False)
        print("Validated", args.entry, validate(args.entry, args.cases))
    elif args.command == "run":
        execute(args.entry, args.cases, args.baseline, args.full, args.output)
    else:
        replay(args.output, args.command == "report")


if __name__ == "__main__":
    main()
