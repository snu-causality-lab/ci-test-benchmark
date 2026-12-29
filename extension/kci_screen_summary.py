"""Validate and summarize the retrospective KCI screen. Accept raw shards or their trial archive."""

import argparse
from collections import defaultdict
import csv
from functools import partial
from hashlib import sha256
import io
import json
import math
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import kci_screen as study, paired_archive
from extension.challenge import check
from extension.check_kci_controls import observations, shards
from extension.check_kci_dimension import compare, gamma_tail, matrix_digest, reference_product, spectral_tail
from extension.kci_controls_summary import difference
from extension.kci_dimension import digest, PLAN as GRID
from extension.kci_dimension_summary import read_trial, resources, write
from extension.kci_screen import BASE, PLAN


N = BASE["counts"]["null"]


def prior_trials(directory, receipt):
    overlap = set(PLAN["methods"]) & set(BASE["methods"])
    hashes, repeated = {}, {}
    for path in shards(directory, receipt):
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                i, m, rep = int(row["case"]), row["method"], int(row["rep"])
                if row["split"] != "null" or i not in (0, 1) or m not in overlap:
                    continue
                key = i, "null", rep
                check(hashes.setdefault(key, row["data_sha256"]) == row["data_sha256"], "unpaired archive")
                check((i, m, rep) not in repeated and row["status"] == "ok", "bad original trial")
                repeated[i, m, rep] = float(row["p"])
    check(len(set(hashes.values())) == 2 * N and len(repeated) == 4 * N, "incomplete original controls")
    return hashes, repeated


def probes(values, hashes):
    """Use explicit centering and spectral shrinkage as in the independent grid checks."""
    tested = 0
    for i in (0, 1):
        for rep in (0, N // 2, N - 1):
            data = observations(BASE, BASE["cases"][i], "null", rep)
            check(matrix_digest(data) == hashes[i, "null", rep], "different probe inputs")
            rng = np.random.default_rng(seed_for(BASE["seed"], i, "null", rep))
            squares = rng.standard_normal((GRID["spectral_draws"], BASE["n"])) ** 2
            for method in PLAN["methods"]:
                spec = GRID["grid"][method]
                a, b = GRID["rules"][spec["rule"]]
                if a == "1/sqrt(d)":
                    a = 1 / math.sqrt(BASE["dz"])
                product = reference_product(data, spec["ridge"], a, b)
                expected = gamma_tail(*product) if spec["mode"] == "gamma" else spectral_tail(*product, squares)
                compare(values[i, method][rep], expected, BASE["alpha"], 1e-10, (i, method, rep))
                tested += 1
    return tested


def transfer(read, emit, *, original, packing=False, results=None):
    starts = study.schedule()
    prior = json.loads(study.PRIOR.read_bytes())
    hashes, repeated = prior_trials(original, prior)
    values = {(i, m): np.full(N, np.nan) for i in (0, 1) for m in PLAN["methods"]}
    costs = defaultdict(list)
    ordered, sidecars = sha256(), sha256()
    source = study.source()
    for j, start in enumerate(starts):
        name = f"kci-screen/{j:04d}"
        data, meta = read(name + ".csv"), read(name + ".json")
        expected = dict(mode="kci-screen", start=start, source=source, sha256=sha256(data).hexdigest(),
                        versions=prior["versions"])
        check(meta == json.dumps(expected).encode(), "wrong shard or metadata")
        ordered.update(sha256(data).digest())
        sidecars.update(sha256(meta).digest())
        rows = csv.DictReader(io.StringIO(data.decode("ascii")), quoting=csv.QUOTE_NONE)
        check(tuple(rows.fieldnames) == study.FIELDS, "wrong trial columns")
        remaining = [{(m, r) for m in PLAN["methods"] for r in range(start, start + BASE["block"])}
                     for _ in (0, 1)]
        for row in rows:
            check(None not in row and row["case"] in ("0", "1"), "unexpected trial")
            i, m, rep = int(row["case"]), row["method"], int(row["rep"])
            p, cost = read_trial(row, (i, "null", start), remaining[i], hashes)
            if m in BASE["methods"]:
                compare(p, repeated.pop((i, m, rep)), BASE["alpha"], 1e-10, (i, m, rep))
            values[i, m][rep] = p
            costs[i, m].append(cost)
        check(not any(remaining), "missing trials")
        emit(name + ".csv", data)
        emit(name + ".json", meta)
    check(not repeated, "missing comparison with v2.2")
    receipt = dict(manifest=digest(study.MANIFEST), source=source, summary=digest(Path(__file__)),
                   ordered_sha256=ordered.hexdigest(), metadata_sha256=sidecars.hexdigest(),
                   shards=len(starts), datasets=len(hashes), trials=sum(map(len, costs.values())),
                   repeated_answers=4 * N, independent_probes=probes(values, hashes))
    return values, costs, receipt


def in_band(p):
    low, high = BASE["band"]
    return bool(np.isfinite(p).all() and low <= np.mean(p <= BASE["alpha"]) <= high)


def summarize(raw, original, output, archive=None):
    check(not output.exists(), "use a fresh output directory")
    process = partial(transfer, original=original)
    if raw.is_file():
        check(archive is None, "cannot repack an archive")
        values, costs, receipt = paired_archive.verify_archive(raw, process)
    else:
        paths = {f"{j:04d}.{suffix}" for j, _ in enumerate(study.schedule()) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == paths, "unexpected or missing shards")
        if archive is not None:
            values, costs, receipt = paired_archive.pack_archive({"kci-screen": raw}, archive, process)
        else:
            values, costs, receipt = process(lambda name: (raw / Path(name).name).read_bytes(), lambda *_: None)
    with study.RATES.open(newline="") as f:
        grid = study.screen(csv.DictReader(f))
    rng = np.random.default_rng(seed_for(BASE["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(BASE["bootstrap"], N))
    rates, contrasts = [], []
    for method in PLAN["methods"]:
        for i, design in enumerate(BASE["cases"][:2]):
            p = values[i, method]
            k, valid = int(np.count_nonzero(p <= BASE["alpha"])), int(np.isfinite(p).sum())
            lo, hi = wilson(k, valid)
            rates.append(dict(method=method, design=design, scheduled=N, completed=valid, failures=N-valid,
                              rejections=k, rate=k/valid if valid else None, rate_lo=lo, rate_hi=hi,
                              worst_low=k/N, worst_high=(k+N-valid)/N, **resources(costs[i, method])))
        left, right = values[1, method], values[0, method]
        contrasts.append(dict(method=method, grid_rejections=grid[method], grid_draws=PLAN["grid_draws"],
                              cancellation_in_band=in_band(right), reinforcement_in_band=in_band(left),
                              **difference(left, right, ix)))
    output.mkdir(parents=True)
    for filename, records in (("rates.csv", rates), ("contrasts.csv", contrasts)):
        write(output / filename, records)
    receipt["tables"] = {name: digest(output / name) for name in ("rates.csv", "contrasts.csv")}
    receipt.update(cancellation=sum(c["cancellation_in_band"] for c in contrasts),
                   reinforcement=sum(c["reinforcement_in_band"] for c in contrasts),
                   both=sum(c["reinforcement_in_band"] and c["cancellation_in_band"] for c in contrasts))
    text = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
    (output / "summary.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("raw", "original", "output"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("--archive", type=Path, help="Write a new deterministic trial archive")
    args = parser.parse_args()
    summarize(args.raw, args.original, args.output, args.archive)
