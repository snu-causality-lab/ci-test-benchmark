"""Replay the frozen v2 challenge for tie counts and a marginal Fisher Z control.

The control tests zero marginal correlation. Its rejection rate under a CI
null is descriptive, especially for binary endpoints. Each dimension of the
same design reuses the endpoints. Only linear cases have a Fisher Z comparator.
"""

import argparse
import csv
from hashlib import sha256
import json
from math import atanh, erfc, isclose, sqrt
from pathlib import Path

import numpy as np

from ci_benchmark.methods import _fisher_z
from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import challenge_summary as summary, check_challenge as independent
from extension.challenge import MANIFEST, PLAN, ROOT, SPLITS, cases, check, panel, source_id
from extension.challenge_summary import digest


RESULTS = ROOT / "results/challenge-v2"
ORDER = int(PLAN["alpha"] * (PLAN["reference"] + 1))


def cell(reference, null, evaluation):
    """Count exact ties. The rank rule rejects strictly below order statistic 12."""
    for p, expected in ((reference, PLAN["reference"]), (null, PLAN["evaluation"]),
                        (evaluation, PLAN["evaluation"])):
        check(len(p) == expected and np.all((0 <= p) & (p <= 1)), "incomplete or invalid stream")
    cutoff = np.sort(reference)[ORDER - 1]
    pool = np.concatenate((reference, null))
    return dict(scheduled=len(evaluation), completed=len(evaluation),
                reference_n=len(reference), reference_completed=len(reference),
                native_rate=np.mean(evaluation <= PLAN["alpha"]), rank_rate=np.mean(evaluation < cutoff),
                reference_at_cutoff=np.count_nonzero(reference == cutoff),
                at_cutoff=np.count_nonzero(evaluation == cutoff),
                pooled_null_tie=int(len(np.unique(pool)) < len(pool)))


def verified_inputs(raw):
    streams, _, shards, datasets = summary.load(raw)
    receipt = json.loads((RESULTS / "summary.json").read_text())
    replay = json.loads((RESULTS / "independent.json").read_text())
    attempts = sum(map(len, streams.values()))
    check(ORDER == 12 and (len(PLAN["cases"]), len(shards), datasets, attempts) == (17, 136, 20400, 96000),
          "unexpected v2 schedule")
    check(all(np.isfinite(p).all() for p in streams.values()), "incomplete v2 calls")
    check((receipt["manifest"], receipt["runner"], receipt["summary"], receipt["shards"],
           receipt["cases"], receipt["datasets"], receipt["attempts"], receipt["failures"]) ==
          (digest(MANIFEST), source_id(), digest(Path(summary.__file__)), shards,
           len(PLAN["cases"]), datasets, attempts, 0), "v2 summary mismatch")
    raw_digest = sha256(b"".join(bytes.fromhex(shards[name]) for name in sorted(shards))).hexdigest()
    checks = dict(raw_ordered_sha256=raw_digest, summary_receipt_sha256=digest(RESULTS / "summary.json"),
                  checker_sha256=digest(Path(independent.__file__)), manifest_sha256=digest(MANIFEST),
                  runner_source_sha256=source_id(), datasets=datasets, raw_rows=attempts,
                  shards=len(shards), failures={}, **independent.verify_rates(RESULTS, PLAN, streams))
    check(all(replay[key] == value for key, value in checks.items()), "independent replay mismatch")
    check(checks["rate_table_sha256"] == receipt["tables"]["rates.csv"], "v2 rates digest mismatch")
    checks["independent_receipt_sha256"] = digest(RESULTS / "independent.json")
    return streams, shards, checks


def cells(streams):
    result = []
    with (RESULTS / "rates.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            i, method, split = int(row["case"]), row["method"], row["split"]
            stats = cell(streams[i, method, "reference"], streams[i, method, "null"], streams[i, method, split])
            check(all(float(row[name]) == stats[name] for name in ("native_rate", "rank_rate")),
                  f"rate mismatch at {i}, {method}, {split}")
            identity = {key: row[key] for key in ("case", "family", "n", "dz", "panel", "method", "split")}
            result.append(dict(**identity, **stats))
    check(len(result) == 320 and sum(r["split"] == "null" for r in result) == 80, "wrong cell counts")
    return result


def marginal_p(case, split, rep, expected_hash):
    data, _ = independent.reconstruct(case, split, rep, PLAN["seed"], None)
    check(independent.matrix_digest(data) == expected_hash, f"data digest mismatch at {case}, {split}, {rep}")
    x, y, z = data
    p = _fisher_z(x, y, z[:, :0], None, None)
    r = abs(float(np.corrcoef(x, y)[0, 1]))
    expected = 0. if r >= 1 else erfc(atanh(r) * sqrt((len(x) - 3) / 2))
    check(isclose(p, expected, abs_tol=1e-12, rel_tol=0), "marginal Fisher Z discrepancy")
    return p


def marginal_streams(raw, shards):
    """Read one hash per draw after summary.load has checked pairing across methods."""
    controls = {}
    for j, (i, _) in enumerate(cases()):
        case = PLAN["cases"][i]
        if case[0] not in ("linear", "binary"):
            continue
        first = PLAN["panels"][panel(case[0])][0]
        path = raw / f"{j:04d}.csv"
        check(digest(path) == shards[path.name], "shard changed during replay")
        with path.open(newline="") as stream:
            for row in csv.DictReader(stream):
                split, rep = row["split"], int(row["rep"])
                if row["method"] != first or split == "reference":
                    continue
                if (i, split) not in controls:
                    controls[i, split] = np.full(PLAN["evaluation"], np.nan)
                controls[i, split][rep] = marginal_p(case, split, rep, row["data_sha256"])
    check(len(controls) == 24 and all(np.isfinite(p).all() for p in controls.values()),
          "incomplete marginal control")
    return controls


def compare(marginal, adjusted, indices):
    """Wilson limits for marginal rejection and paired bootstrap limits for marginal minus adjusted."""
    n, count = len(marginal), int(marginal.sum())
    lo, hi = wilson(count, n)
    other = rate = marginal_only = adjusted_only = differences = None
    if adjusted is not None:
        other = int(adjusted.sum())
        rate = other / n
        delta = marginal.astype(np.int8) - adjusted
        marginal_only, adjusted_only = np.count_nonzero(delta == 1), np.count_nonzero(delta == -1)
        differences = delta[indices].mean(axis=1)
    return dict(scheduled=n, marginal_rejections=count, marginal_rate=count / n, marginal_lo=lo,
                marginal_hi=hi, adjusted_rejections=other, adjusted_rate=rate, marginal_only=marginal_only,
                adjusted_only=adjusted_only, **summary.interval(differences, "diff"))


def marginal_rows(controls, streams):
    rows, shared = [], {}
    for i, (family, n, dz) in enumerate(PLAN["cases"]):
        if family not in ("linear", "binary"):
            continue
        rng = np.random.default_rng(seed_for(PLAN["seed"], family, n, "paired"))
        if family == "linear":
            # Skip the reference indices to align with the published evaluation resamples.
            summary.samples(rng, PLAN["bootstrap"], PLAN["reference"])
        for split in SPLITS[1:]:
            p = controls[i, split]
            check(np.array_equal(shared.setdefault((family, n, split), p), p),
                  "marginal control changed across nested dimensions")
            adjusted = indices = None
            if family == "linear":
                adjusted = streams[i, "fisher_z", split] <= PLAN["alpha"]
                indices = summary.samples(rng, PLAN["bootstrap"], PLAN["evaluation"])
            rows.append(dict(case=i, family=family, n=n, dz=dz, panel=panel(family), split=split,
                             **compare(p <= PLAN["alpha"], adjusted, indices)))
    return rows


def panel_difference(differences, selected):
    """Summarize one paired contrast, counting every resample without an eligible case."""
    count = selected.sum(axis=0)
    sums = np.where(selected, differences, 0.).sum(axis=0)
    available = count[1:] > 0
    ratios = sums[1:][available] / count[1:][available]
    lo, hi = np.quantile(ratios, [.025, .975]) if ratios.size else (None, None)
    return dict(retained=count[0], resamples=len(available), empty=(~available).sum(),
                diff=sums[0] / count[0] if count[0] else None, diff_lo=lo, diff_hi=hi)


def paired_panels(streams):
    """Keep endpoints, methods and nested dimensions paired, refitting every cutoff."""
    rows = []
    lower, upper = PLAN["attained_band"]
    for kind, methods in PLAN["panels"].items():
        keep, effects = [], []
        for i, (family, n, _) in enumerate(PLAN["cases"]):
            if panel(family) != kind:
                continue
            rng = np.random.default_rng(seed_for(PLAN["seed"], family, n, "paired"))
            rx = summary.samples(rng, PLAN["bootstrap"], PLAN["reference"])
            rates = []
            for split in SPLITS[1:]:
                ix = summary.samples(rng, PLAN["bootstrap"], PLAN["evaluation"])
                rates.append(np.stack([summary.bootstrap(streams[i, m, split], streams[i, m, "reference"],
                                                         ix, rx, PLAN["alpha"])[1] for m in methods]))
            keep.append(((rates[0] >= lower) & (rates[0] <= upper)).all(axis=0))
            effects.append(np.stack(rates[1:]))
        screened, estimates = np.stack(keep), np.stack(effects)
        for rule, selected in (("complete", np.ones_like(screened)), ("screened", screened)):
            for j, name in enumerate(SPLITS[2:]):
                for k, method in enumerate(methods[1:], start=1):
                    diff = estimates[:, j, k] - estimates[:, j, 0]
                    rows.append(dict(panel=kind, effect=name, rule=rule, method=method, baseline=methods[0],
                                     scheduled=len(keep), **panel_difference(diff, selected)))
    return rows


def run(raw, destination):
    check(not destination.exists(), "use a fresh destination")
    streams, shards, checks = verified_inputs(raw)
    all_cells = cells(streams)
    controls = marginal_streams(raw, shards)
    contrasts = marginal_rows(controls, streams)
    draws = sum(row["scheduled"] for row in contrasts)
    pairs = sum(row["scheduled"] for row in contrasts if row["adjusted_rate"] is not None)
    check((draws, pairs) == (5760, 3840), "wrong marginal or paired counts")
    destination.mkdir(parents=True)
    tables = {}
    for name, rows in (("challenge-cells.csv", all_cells), ("challenge-marginal.csv", contrasts),
                       ("challenge-paired.csv", paired_panels(streams))):
        path = destination / name
        with path.open("x", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        tables[name] = digest(path)
    receipt = dict(diagnostics_sha256=digest(Path(__file__)), inputs=checks, tables=tables,
                   alpha=PLAN["alpha"], reference_order=ORDER, cell_rows=len(all_cells),
                   marginal_rows=len(contrasts), marginal_draws=draws, adjusted_pairs=pairs,
                   bootstrap=PLAN["bootstrap"], marginal_difference="marginal minus adjusted native rejection",
                   panel_difference="method minus baseline calibrated power")
    with (destination / "challenge-diagnostics.json").open("x") as stream:
        stream.write(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(run(args.raw, args.destination))
