"""Check, archive and replay the comparison of four tuning settings per test."""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
from itertools import combinations
import json
from math import erfc, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import warnings

import numpy as np
from scipy.spatial.distance import cdist

from extension import equal_tuning as study, kci_inference, paired_archive
from extension.challenge import PLAN as ORIGINAL, ROOT, SPLITS, check
from extension.challenge_summary import interval, samples
from extension.check_challenge import matrix_digest, reconstruct
from extension.check_kci_dimension import compare
from extension.equal_tuning import PLAN, digest
from extension.kci_dimension_summary import identify, read_trial, resources, write
from extension.kci_inference import DEVELOPMENT
from extension.replay_selection import compare as check_outputs
from extension.sign_extension_check import entropy


PUBLISHED = ROOT / "results/equal-tuning"
PACKAGES = PLAN["versions"]["packages"]


def metadata(payload, task, source, checksum, packing):
    record = json.loads(payload)
    expected = dict(task=list(task), mode="equal", source=source, sha256=checksum,
                    **PLAN["versions"], host="withheld")
    check("host" in record and dict(record, host="withheld") == expected, "wrong shard metadata")
    clean = json.dumps(expected).encode()
    check(packing or payload == clean, "noncanonical or unredacted sidecar")
    return clean


def read_block(payload, task, hashes):
    i, split, start = task
    rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
    check(tuple(rows.fieldnames) == study.FIELDS, "wrong trial fields")
    remaining = {(m, r) for m in PLAN["methods"] for r in range(start, start + PLAN["block"])}
    for row in rows:
        check(None not in row and None not in row.values(), "malformed trial")
        # The common reader accepts numerical failures. The port can also
        # signal an invalid p-value or a backend error with these two names.
        trial = dict(row, status="ArithmeticError") if row["status"] in ("ValueError", "RuntimeError") else row
        p, cost = read_trial(trial, task, remaining, hashes)
        m, rep = row["method"], int(row["rep"])
        expected = (i, m, split, rep, hashes[i, split, rep], p if np.isfinite(p) else "", row["status"], *cost)
        check(tuple(row.values()) == tuple(map(str, expected)), "noncanonical trial")
        yield m, rep, p, cost, row["status"]
    check(not remaining, "missing trials")


def probes(data, seed):
    """Use direct library calls, and a spectral fit independent of the ridge solver."""
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT

    x, y, z = data

    class Hybrid(KCI_CInd):
        def kernel_matrix(self, *args, **kwargs):
            a = KCI_CInd(est_width="median").kernel_matrix(*args, **kwargs)
            b = KCI_CInd(est_width="empirical").kernel_matrix(*args, **kwargs)
            if self.use_median_xy:
                return (*a[:2], *b[2:])
            return (*b[:2], *a[2:])

    for rule in ("empirical", "median", "median_xy", "median_z"):
        if rule in ("empirical", "median"):
            test = KCI_CInd(est_width=rule, use_gp=False, approx=True)
        else:
            test = Hybrid(use_gp=False, approx=True)
            test.use_median_xy = rule == "median_xy"
        yield "cl_" + rule, test.compute_pvalue(x[:, None], y[:, None], z)[0], 1e-6
    first = int(np.random.default_rng(seed).integers(0, 2**32, dtype=np.uint32))
    state = np.random.get_state()
    try:
        for count in (100, 25, 50, 200):
            np.random.seed(first)
            test = RCIT(approx="lpd4", num_f=count, num_f2=5, rcit=False)
            yield f"rcot_{count}", test.compute_pvalue(x[:, None], y[:, None], z)[0], 1e-6
    finally:
        np.random.set_state(state)
    n = len(x)
    h = np.eye(n) - 1 / n
    z = z / z.std(axis=0)
    distances = cdist(z, z, "sqeuclidean")
    gram = h @ np.exp(-distances / (2 * np.median(distances[distances > 0]))) @ h
    values, basis = np.linalg.eigh(gram)
    target = basis.T @ (h @ np.column_stack((x, y)))
    for ridge in (.001, .0001, .01, .1):
        products = ((basis / (1 + values / (n * ridge))) @ target).prod(axis=1)
        yield f"gcm_krr_{ridge}", erfc(abs(products.mean()) * sqrt(n / 2) / products.std()), 1e-10


def transfer(read, emit, *, packing=False, results=None):
    code = study.runner_hash()
    tasks = study.schedule()
    costs, failures, seen = defaultdict(list), Counter(), set()
    streams = {i: {(m, s): np.full(n, np.nan) for m in PLAN["methods"] for s, n in PLAN["counts"].items()}
               for i in PLAN["cases"]}
    ordered, sidecars = sha256(), sha256()
    checked = Counter()
    for j, task in enumerate(tasks):
        i, split, start = task
        name = f"equal-tuning/{j:04d}"
        payload = read(name + ".csv")
        checksum = sha256(payload)
        meta = metadata(read(name + ".json"), task, code, checksum.hexdigest(), packing)
        case = ORIGINAL["cases"][i]
        seed = PLAN["seed"] if split in DEVELOPMENT else ORIGINAL["seed"]
        label = split.removeprefix("dev_")
        hashes = {}
        for rep in range(start, start + PLAN["block"]):
            data, _ = reconstruct(case, label, rep, seed, None)
            hashes[i, split, rep] = matrix_digest(data)
            seen.add(hashes[i, split, rep])
            if rep == 0:
                example = data
        for method, rep, p, cost, status in read_block(payload, task, hashes):
            streams[i][method, split][rep] = p
            costs[i, method, split].append(cost)
            if status != "ok":
                failures[status] += 1
        if start == 0 and split in ("dev_null", "null", "local_3"):
            rng_seed = entropy(seed, "rcot_causal_learn", *case[:2], label, 0)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                for m, expected, tol in probes(example, rng_seed):
                    actual = streams[i][m, split][0]
                    if np.isfinite(actual):
                        compare(actual, expected, PLAN["alpha"], tol, (i, m, split))
                        checked[m] += 1
        ordered.update(checksum.digest())
        sidecars.update(sha256(meta).digest())
        emit(name + ".csv", payload)
        emit(name + ".json", meta)
    check(len(seen) == len(PLAN["cases"]) * sum(PLAN["counts"].values()), "missing or repeated datasets")
    check(sum(checked.values()) + sum(failures.values()) >= 3 * len(PLAN["cases"]) * len(PLAN["methods"]),
          "missing numerical checks")
    return streams, costs, dict(source=code, manifest=digest(study.MANIFEST), summary=digest(Path(__file__)),
                                versions=PLAN["versions"], datasets=len(seen), failures=failures, shards=len(tasks),
                                trials=sum(map(len, costs.values())), numerical_checks=checked,
                                ordered_sha256=ordered.hexdigest(), metadata_sha256=sidecars.hexdigest())


def select(plan, case, methods, streams, indices):
    """Repeat the decision in development resamples. Row zero uses all original draws."""
    rows = kci_inference.select(dict(plan, methods=methods), case, streams)
    counts = {}
    for s in DEVELOPMENT:
        rejected = np.column_stack([streams[m, s] <= plan["alpha"] for m in methods])
        counts[s] = rejected[indices[s]].sum(axis=1)
    lo, hi = plan["band"]
    size = counts["dev_null"] / indices["dev_null"].shape[1]
    eligible = (lo <= size) & (size <= hi) & np.array([r["complete"] for r in rows])
    power = sum(counts[s] for s in DEVELOPMENT[1:])
    # An all-ineligible row and a tie both return the earliest maximum.
    winner = np.argmax(np.where(eligible, power, -1), axis=1)
    fallback = ~eligible.any(axis=1)
    for j, row in enumerate(rows):
        check(row["chosen"] == (j == winner[0]) and row["fallback"] == fallback[0],
              "development choice changed")
        row.update(bootstrap_weight=float(np.mean(winner[1:] == j)), fallback_rate=float(fallback[1:].mean()))
    return rows, np.asarray(methods)[winner]


def contrast(rates, left, right):
    """Share resample indices across the fixed and reselected arms, including reference nulls."""
    a, b = rates[left[0]], rates[right[0]]
    fixed = a - b if a is not None and b is not None else None
    result = interval(fixed, "diff")
    repeated = None
    if all(rates[m] is not None for m in set(left) | set(right)):
        repeated = np.asarray([rates[m][i] - rates[n][i] for i, (m, n) in enumerate(zip(left, right, strict=True))])
        check(repeated[0] == fixed[0], "observed comparison changed")
    bounds = interval(repeated, "reselect")
    return dict(result, reselect_mean=None if repeated is None else repeated[1:].mean(),
                reselect_lo=bounds["reselect_lo"], reselect_hi=bounds["reselect_hi"])


def analyze(streams, costs):
    tables = defaultdict(list)
    groups = PLAN["groups"]
    low, high = PLAN["band"]
    for i, data in streams.items():
        info = identify(i)
        # Share the indices across methods and nested dimensions within a mechanism.
        indices = {s: samples(np.random.default_rng(entropy(PLAN["seed"], info["family"], "equal", s)),
                              PLAN["bootstrap"], n) for s, n in PLAN["counts"].items()}
        chosen = {}
        for group, methods in groups.items():
            rows, chosen[group] = select(PLAN, i, methods, data, indices)
            for row in rows:
                tables["selection"].append(dict(**info, group=group, default=row["method"] == methods[0], **row))
            for label, splits in (("development", DEVELOPMENT), ("reference", ("reference",)),
                                  ("evaluation", SPLITS[1:])):
                records = [r for m in methods for s in splits for r in costs[i, m, s]]
                completed = sum(np.isfinite(data[m, s]).sum() for m in methods for s in splits)
                tables["costs"].append(dict(case=i, **info, group=group, phase=label, calls=len(records),
                                            completed=completed, total_wall_s=sum(r[0] for r in records),
                                            **resources(records)))
        pairs = [(g, g, np.repeat(ms[0], PLAN["bootstrap"] + 1)) for g, ms in groups.items()]
        pairs += [(a, b, chosen[b]) for a, b in combinations(groups, 2)]
        eligible = {}
        for s in SPLITS[1:]:
            meta = dict(case=i, **info, split=s)
            draws = {}
            for m in PLAN["methods"]:
                group = study.SETTINGS[m][0]
                stats, draws[m] = kci_inference.evaluate(data[m, s], data[m, "reference"],
                                                        indices[s], indices["reference"], PLAN["alpha"])
                for mode in kci_inference.MODES:
                    if s == "null":
                        eligible[m, mode] = draws[m][mode] is not None and low <= stats[mode + "_rate"] <= high
                    stats[mode + "_eligible"] = eligible[m, mode] and draws[m][mode] is not None
                tables["rates"].append(dict(meta, group=group, method=m, default=m == groups[group][0],
                                            chosen=m == chosen[group][0], **stats, **resources(costs[i, m, s])))
            for group, other, right in pairs:
                left = chosen[group]
                row = dict(meta, group=group, comparator=other, comparison="default" if group == other else "tuned",
                           method=left[0], control=right[0])
                for mode in kci_inference.MODES:
                    rates = {m: v[mode] for m, v in draws.items()}
                    for key, value in contrast(rates, left, right).items():
                        row[mode + "_" + key] = value
                    row[mode + "_eligible"] = all(eligible[m, mode] and rates[m] is not None
                                                  for m in (left[0], right[0]))
                tables["contrasts"].append(row)
    return tables


def check_previous(rows):
    """Check both reported rates on all 192 overlapping evaluation rows."""
    expected = {}
    for folder, methods, pin in (
        ("kci-dimension", {m: m for m in PLAN["groups"]["kci"]},
         "d8be855955fcd326f60f46c1e713039cb72b63bdebfc6c367437af6031518c5f"),
        ("challenge-v2", {"rcot_causal_learn": "rcot_100", "gcm_krr": "gcm_krr_0.001"},
         "3547213cc61e7657617b9c1319ff2fa79408ead36e41a5d05ebac1439d002466"),
    ):
        path = ROOT / "results" / folder / "rates.csv"
        check(digest(path) == pin, "previous results changed")
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                i, m = int(row["case"]), row["method"]
                if i in PLAN["cases"] and m in methods:
                    expected[i, methods[m], row["split"]] = row
    check(len(expected) == 192, "missing comparison rows")
    checked = 0
    for row in rows:
        key = row["case"], row["method"], row["split"]
        previous = expected.pop(key, None)
        if previous is not None and row["completed"] == row["scheduled"] and row["rank_rate"] is not None:
            check(all(row[k] == float(previous[k]) for k in ("native_rate", "rank_rate", "completed")),
                  f"historical rate changed for {key}")
            checked += 1
    check(not expected, "incomplete cross-check")
    return checked


def summarize(raw, output, archive=None, verify=None):
    check(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    if raw.is_file():
        check(archive is None, "cannot repack a release")
        if verify is not None:
            pin = json.loads((verify / "summary.json").read_bytes())["archive_sha256"]
            check(digest(raw) == pin, "wrong release archive")
        streams, costs, report = paired_archive.verify_archive(raw, transfer)
        archive = raw
    else:
        check(archive is not None, "supply a fresh archive path")
        names = {f"{j:04d}.{suffix}" for j in range(len(study.schedule())) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == names, "missing or extra files")
        streams, costs, report = paired_archive.pack_archive({"equal-tuning": raw}, archive, transfer)
    tables = analyze(streams, costs)
    report.update(archive_sha256=digest(archive), tables={}, prior_rows_checked=check_previous(tables["rates"]))
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp) / "tables"
        work.mkdir()
        for name, rows in tables.items():
            path = work / (name + ".csv")
            write(path, rows)
            report["tables"][path.name] = digest(path)
        (work / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            check(check_outputs(verify, work) == 5, "missing outputs")
        work.rename(output)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, help="Original shard directory or trial archive")
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, help="Fresh archive path when packing raw shards")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    group.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    summarize(args.raw, args.output, args.archive, args.verify_dir)
