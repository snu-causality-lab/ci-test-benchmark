"""Compare native KCI and Fisher Z decisions with matched and transferred rank cutoffs."""

import argparse
import csv
from functools import partial
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ci_benchmark.metrics import reference_ranks, wilson
from ci_benchmark.runner import seed_for
from extension import kci_conservative as study, paired_archive
from extension.challenge import check
from extension.kci_conservative import BASE, PLAN, controls
from extension.kci_dimension import FIELDS, ROOT, digest
from extension.kci_dimension_summary import read_trial, write
from extension.replay_selection import compare


RESULTS = ROOT / "results"
PUBLISHED = RESULTS / "kci-rank-transfer"
ORIGINAL = RESULTS / "kci-controls"
EXPANDED = RESULTS / "kci-conservative"
ARCHIVES = {ORIGINAL: "kci-controls-v2.2.0.tar.gz", EXPANDED: "kci-conservative-v2.6.0.tar.gz"}
CONTROL = "fisher_all"
METHODS = (*PLAN["methods"], CONTROL)
SIGNS = BASE["cases"][:2]
RULES = ("native", "matched", "transferred")
REFERENCE = 1000
ALPHA = .05


def archive_pin(folder, suite):
    name = ARCHIVES[suite]
    receipts = [line.split() for line in (suite / "SHA256SUMS").read_text().splitlines()]
    pins = [pin for pin, asset in receipts if asset == name]
    check(len(pins) == 1 and digest(folder / name) == pins[0], f"wrong release asset {name}")
    return pins[0]


def read_streams(read, emit, *, original, receipt, hashes, results=None):
    """Read the original controls first. All later calls must match their dataset identifiers."""
    module = controls if original else study
    tasks = module.schedule()
    methods = module.PLAN["methods"]
    check(receipt["manifest"] == digest(module.MANIFEST) and receipt["source"] == module.source()
          and receipt["shards"] == len(tasks), "different study source or schedule")
    folder = "controls" if original else "kci-conservative"
    cases = range(3) if original else PLAN["cases"]
    data = {(i, split, m): np.full(n, np.nan) for i in cases
            for split, n in BASE["counts"].items() for m in methods}
    ordered, metadata = sha256(), sha256()
    for j, task in enumerate(tasks):
        split, start = task[-2:]
        indices = (task[0],) if original else cases
        name = f"{folder}/{j:04d}"
        payload = read(name + ".csv")
        ordered.update(sha256(payload).digest())
        # v2.2.0 puts every sidecar at the end. v2.6.0 interleaves CSV and JSON files.
        if not original:
            metadata.update(sha256(read(name + ".json")).digest())
        rows = csv.DictReader(io.StringIO(payload.decode("ascii")), quoting=csv.QUOTE_NONE)
        check(tuple(rows.fieldnames) == FIELDS, "incorrect trial columns")
        remaining = {i: {(m, r) for m in methods for r in range(start, start + BASE["block"])}
                     for i in indices}
        for row in rows:
            i, m, rep = int(row["case"]), row["method"], int(row["rep"])
            check(i in remaining and None not in row and None not in row.values(), "unexpected observation")
            if original:
                hashes.setdefault((i, split, rep), row["data_sha256"])
            p, _ = read_trial(row, (i, split, start), remaining[i], hashes)
            check(np.isfinite(p), "missing answer")
            data[i, split, m][rep] = p
        check(not any(remaining.values()), "incomplete trial block")
    if original:
        for j in range(len(tasks)):
            metadata.update(sha256(read(f"controls/{j:04d}.json")).digest())
    check(ordered.hexdigest() == receipt["ordered_sha256"] and metadata.hexdigest() == receipt["metadata_sha256"],
          "wrong shard hashes")
    check(len(hashes) == len(set(hashes.values())) == 12000, "unpaired data or duplicate draws")
    check(sum(map(len, data.values())) == receipt["trials"], "unexpected call count")
    return data


def check_native(data, path, pin):
    check(digest(path) == pin, "changed native rates")
    remaining = set(data)
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            key = BASE["cases"].index(row["design"]), row["split"], row["method"]
            check(key in remaining, "unknown or duplicate native rate")
            remaining.remove(key)
            p = data[key]
            check(len(p) == int(row["scheduled"]) == int(row["completed"])
                  and np.isfinite(p).all() and int(row["rejections"]) == np.count_nonzero(p <= ALPHA),
                  "different native counts")
    check(not remaining, "missing native rate")


def inputs(folder):
    check(len(set(METHODS)) == 23 and BASE["alpha"] == ALPHA and BASE["bootstrap"] == 2000
          and BASE["counts"] == {"null": 2000, "local_3": 2000}, "unexpected inputs")
    pins = {name: archive_pin(folder, suite) for suite, name in ARCHIVES.items()}
    hashes, data, receipts = {}, {}, {}
    for suite, name in ARCHIVES.items():
        original = suite == ORIGINAL
        path = suite / ("controls.json" if original else "summary.json")
        record = json.loads(path.read_bytes())
        receipts[suite.name] = digest(path)
        reader = partial(read_streams, original=original, receipt=record, hashes=hashes)
        data[suite] = paired_archive.verify_archive(folder / name, reader)
        if original:
            check_native(data[suite], suite / "controls.csv", record["table"])
        else:
            check_native(data[suite], suite / "rates.csv", record["tables"]["rates.csv"])
    values = data[EXPANDED]
    common = data[ORIGINAL].keys() & values.keys()
    check(len(common) == 16, "unexpected overlap")
    for key in common:
        a, b = data[ORIGINAL][key], values[key]
        check(np.max(np.abs(a - b)) <= 1e-6 and np.array_equal(a <= ALPHA, b <= ALPHA),
              "changed shared answers")
    values.update({k: v for k, v in data[ORIGINAL].items() if k[0] in (0, 1) and k[2] == CONTROL})
    return values, dict(archives=pins, receipts=receipts, shared_answers=sum(len(values[k]) for k in common),
                        analyzed_answers=sum(map(len, values.values())), new_ci_calls=0)


def indices(n, role, draws):
    """Row zero gives the estimate. All methods and signs use identical paired indices."""
    rng = np.random.default_rng(seed_for(BASE["seed"], "kci-rank-transfer", role))
    return np.vstack((np.arange(n), rng.integers(n, size=(draws, n))))


def thresholds(ref, ix):
    # Inclusive ranks reject strictly below the kth smallest reference value, including under ties.
    k = (len(ref) + 1) // 20
    check(k > 0, "reference sample too small")
    return np.partition(ref[ix], k - 1, axis=1)[:, k - 1]


def decisions(p, sample, ref=None, cut=None):
    """Return observed decisions and paired rejection counts for all bootstrap samples."""
    if ref is None:
        return p <= ALPHA, np.count_nonzero(sample <= ALPHA, axis=1)
    observed = reference_ranks(ref, p) <= ALPHA
    check(np.array_equal(observed, p < cut[0]), "cutoff and inclusive ranks disagree")
    return observed, np.count_nonzero(sample < cut[:, None], axis=1)


def limits(counts, n):
    lo, hi = np.quantile(counts[1:] / n, [.025, .975])
    return dict(lo=lo, hi=hi)


def contrast(left, right):
    a, x = left
    b, y = right
    d = x - y
    only_a, only_b = np.count_nonzero(a & ~b), np.count_nonzero(b & ~a)
    check(d[0] == only_a - only_b, "unpaired decisions")
    return dict(n=len(a), left_only=only_a, right_only=only_b, diff=d[0] / len(a), **limits(d, len(a)))


def analyze(values, methods=METHODS, draws=BASE["bootstrap"], reference=REFERENCE):
    rx = indices(reference, "reference", draws)
    rates, pairs = [], []
    for split, total in BASE["counts"].items():
        n = total - reference if split == "null" else total
        ix = indices(n, split, draws)
        decisions_by_key = {}
        for m in methods:
            refs = [values[i, "null", m][:reference] for i in (0, 1)]
            bounds = [thresholds(r, rx) for r in refs]
            for i, design in enumerate(SIGNS):
                # Both signs reserve the same null replicates, including during transfer.
                p = values[i, split, m][-n:]
                sample = p[ix]
                sources = (None, i, 1 - i)
                for rule, source in zip(RULES, sources, strict=True):
                    ref = None if source is None else refs[source]
                    cut = None if source is None else bounds[source]
                    observed, counts = decisions(p, sample, ref, cut)
                    decisions_by_key[m, i, rule] = observed, counts
                    check(counts[0] == observed.sum(), "different bootstrap origin")
                    boundary = ALPHA if source is None else cut[0]
                    interval = (dict(zip(("lo", "hi"), wilson(int(counts[0]), n), strict=True))
                                if source is None else limits(counts, n))
                    rates.append(dict(method=m, design=design, split=split, rule=rule,
                                      reference_design="" if source is None else SIGNS[source],
                                      reference_n=0 if source is None else reference, cutoff=boundary,
                                      reference_at_cutoff=0 if source is None else np.count_nonzero(ref == boundary),
                                      evaluation_at_cutoff=np.count_nonzero(p == boundary),
                                      scheduled=n, completed=n, rejections=counts[0], rate=counts[0] / n, **interval))
        for m in methods:
            for i, design in enumerate(SIGNS):
                comparisons = [("matched", m, "native"), ("transferred", m, "matched")]
                if m != CONTROL:
                    comparisons.extend((r, CONTROL, r) for r in RULES)
                for rule, other, baseline in comparisons:
                    diff = contrast(decisions_by_key[m, i, rule], decisions_by_key[other, i, baseline])
                    pairs.append(dict(design=design, split=split, left_method=m, left_rule=rule,
                                      right_method=other, right_rule=baseline, **diff))
    return rates, pairs


def run(folder, output, verify=None):
    check(not output.exists() and not output.is_symlink(), "use a fresh output directory")
    values, receipt = inputs(folder)
    rates, pairs = analyze(values)
    check(len(rates) == 276 and len(pairs) == 448, "incomplete tables")
    receipt.update(analysis_sha256=digest(Path(__file__)), alpha=ALPHA, bootstrap=BASE["bootstrap"],
                   reference_null_reps=[0, REFERENCE - 1], evaluation_null_reps=[REFERENCE, 1999],
                   alternative_reps=[0, 1999], tables={})
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        staging = Path(tmp) / "tables"
        staging.mkdir()
        for name, rows in (("rates.csv", rates), ("contrasts.csv", pairs)):
            write(staging / name, rows)
            receipt["tables"][name] = digest(staging / name)
        (staging / "summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        if verify is not None:
            check(compare(verify, staging) == 3, "wrong output count")
        staging.rename(output)
    print(f"{receipt['analyzed_answers']} published answers, {len(rates)} rates, {len(pairs)} paired differences.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing both release archives")
    parser.add_argument("output", type=Path, help="Fresh output directory")
    verification = parser.add_mutually_exclusive_group()
    verification.add_argument("--verify", dest="verify_dir", action="store_const", const=PUBLISHED)
    verification.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    run(args.folder, args.output, args.verify_dir)
