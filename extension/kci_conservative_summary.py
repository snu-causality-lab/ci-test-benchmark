"""Summarize native size and power for all 22 settings and check the overlapping archives."""

import argparse
from collections import defaultdict
import csv
from functools import partial
from hashlib import sha256
import io
import json
from pathlib import Path

import numpy as np

from ci_benchmark.metrics import wilson
from ci_benchmark.runner import seed_for
from extension import kci_conservative as study, kci_screen_summary, paired_archive
from extension.challenge import check
from extension.check_kci_controls import native_mixture, observations, shards
from extension.check_kci_dimension import compare, gamma_tail, matrix_digest, reference_product, spectral_tail
from extension.kci_conservative import BASE, PLAN, previous
from extension.kci_controls_summary import difference
from extension.kci_dimension import digest, PLAN as GRID
from extension.kci_dimension_summary import read_trial, resources, write


def controls(directory, receipt):
    """Index the four shared v2.2.0 configurations on both signs and splits."""
    overlap = set(PLAN["methods"]) & set(BASE["methods"])
    hashes, repeated = {}, {}
    for path in shards(directory, receipt):
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                i, m, s, r = int(row["case"]), row["method"], row["split"], int(row["rep"])
                if i not in PLAN["cases"] or m not in overlap:
                    continue
                check(hashes.setdefault((i, s, r), row["data_sha256"]) == row["data_sha256"], "unpaired inputs")
                check((i, s, m, r) not in repeated and row["status"] == "ok", "bad original answer")
                repeated[i, s, m, r] = float(row["p"])
    check(len(set(hashes.values())) == len(hashes) == 8000 and len(repeated) == 32000, "missing v2.2 calls")
    return hashes, repeated


def probes(values, hashes):
    """Check the first draw per sign and split by eigendecomposition or direct backend calls."""
    from causallearn.utils.KCI.KCI import KCI_CInd
    tested = 0
    for i in PLAN["cases"]:
        for split in PLAN["splits"]:
            data = observations(BASE, BASE["cases"][i], split, 0)
            check(matrix_digest(data) == hashes[i, split, 0], "probe draw changed")
            rng = np.random.default_rng(seed_for(BASE["seed"], i, split, 0))
            squares = rng.standard_normal((GRID["spectral_draws"], BASE["n"])) ** 2
            for method in PLAN["methods"]:
                spec = GRID["grid"][method]
                if method == "cl_empirical":
                    x, y, z = data
                    kci = KCI_CInd(est_width="empirical", use_gp=False, approx=True)
                    expected = kci.compute_pvalue(x[:, None], y[:, None], z)[0]
                elif method == "cl_median_xy":
                    expected = native_mixture(data)
                else:
                    a, b = GRID["rules"][spec["rule"]]
                    if a == "1/sqrt(d)":
                        a = 1 / np.sqrt(BASE["dz"])
                    product = reference_product(data, spec["ridge"], a, b)
                    expected = gamma_tail(*product) if spec["mode"] == "gamma" else spectral_tail(*product, squares)
                key = i, split, method
                compare(values[key][0], expected, BASE["alpha"], 1e-6, key)
                tested += 1
    return tested


def compare_screen(path, original, values):
    if path is None:
        return 0
    check(digest(path) == PLAN["screen_archive_sha256"], "wrong screen archive")
    process = partial(kci_screen_summary.transfer, original=original)
    old, _, receipt = paired_archive.verify_archive(path, process)
    total = 0
    for (i, m), answers in old.items():
        for rep, p in enumerate(answers):
            compare(values[i, "null", m][rep], p, BASE["alpha"], 1e-10, (i, m, rep))
            total += 1
    check(total == receipt["trials"] == 24000, "missing screen comparison")
    return total


def transfer(read, emit, *, original, screen, packing=False, results=None):
    tasks = study.schedule()
    prior = json.loads(previous.PRIOR.read_bytes())
    hashes, repeated = controls(original, prior)
    values = {(i, s, m): np.full(BASE["counts"][s], np.nan)
              for i in PLAN["cases"] for s in PLAN["splits"] for m in PLAN["methods"]}
    costs = defaultdict(list)
    ordered, sidecars = sha256(), sha256()
    source = study.source()
    for j, (split, start) in enumerate(tasks):
        name = f"kci-conservative/{j:04d}"
        data, meta = read(name + ".csv"), read(name + ".json")
        expected = dict(mode="kci-conservative", split=split, start=start, source=source,
                        sha256=sha256(data).hexdigest(), versions=prior["versions"])
        check(meta == json.dumps(expected).encode(), "wrong shard or metadata")
        ordered.update(sha256(data).digest())
        sidecars.update(sha256(meta).digest())
        rows = csv.DictReader(io.StringIO(data.decode("ascii")), quoting=csv.QUOTE_NONE)
        check(tuple(rows.fieldnames) == study.FIELDS, "wrong trial columns")
        remaining = [{(m, r) for m in PLAN["methods"] for r in range(start, start + BASE["block"])}
                     for _ in PLAN["cases"]]
        for row in rows:
            check(None not in row and row["case"] in ("0", "1"), "unexpected trial")
            i, m, rep = int(row["case"]), row["method"], int(row["rep"])
            p, cost = read_trial(row, (i, split, start), remaining[i], hashes)
            key = i, split, m
            if m in BASE["methods"]:
                compare(p, repeated.pop((*key, rep)), BASE["alpha"], 1e-6, (*key, rep))
            values[key][rep] = p
            costs[key].append(cost)
        check(not any(remaining), "missing trials")
        emit(name + ".csv", data)
        emit(name + ".json", meta)
    check(not repeated, "missing comparison with v2.2")
    receipt = dict(manifest=digest(study.MANIFEST), source=source, summary=digest(Path(__file__)),
                   ordered_sha256=ordered.hexdigest(), metadata_sha256=sidecars.hexdigest(),
                   shards=len(tasks), datasets=len(hashes), trials=sum(map(len, costs.values())),
                   v22_answers=32000, v25_answers=compare_screen(screen, original, values),
                   numerical_probes=probes(values, hashes))
    return values, costs, receipt


def rate(p):
    n = len(p)
    k, valid = int(np.count_nonzero(p <= BASE["alpha"])), int(np.isfinite(p).sum())
    lo, hi = wilson(k, valid)
    return dict(scheduled=n, completed=valid, failures=n-valid, rejections=k, rate=k/valid if valid else None,
                rate_lo=lo, rate_hi=hi, worst_low=k/n, worst_high=(k+n-valid)/n)


def overview(method, count, cells):
    row = dict(method=method, grid_rejections=count, grid_draws=previous.PLAN["grid_draws"])
    complete = True
    for i in PLAN["cases"]:
        sign = BASE["cases"][i]
        null, alt = cells[i, "null", method], cells[i, "local_3", method]
        row[sign + "_size"] = null["rate"]
        row[sign + "_size_upper"] = null["rate_hi"]
        row[sign + "_power"] = alt["rate"]
        complete &= null["failures"] == alt["failures"] == 0
    row["complete"] = complete
    row["both_upper_at_most_075"] = complete and all(
        cells[i, "null", method]["rate_hi"] <= BASE["band"][1] for i in PLAN["cases"])
    return row


def summarize(raw, original, output, archive=None, screen=None):
    check(not output.exists(), "use a fresh output directory")
    process = partial(transfer, original=original, screen=screen)
    if raw.is_file():
        check(archive is None, "cannot repack an archive")
        values, costs, receipt = paired_archive.verify_archive(raw, process)
    else:
        paths = {f"{j:04d}.{suffix}" for j, _ in enumerate(study.schedule()) for suffix in ("csv", "json")}
        check({p.name for p in raw.iterdir()} == paths, "unexpected or missing shards")
        if archive is not None:
            values, costs, receipt = paired_archive.pack_archive({"kci-conservative": raw}, archive, process)
        else:
            values, costs, receipt = process(lambda name: (raw / Path(name).name).read_bytes(), lambda *_: None)
    with previous.RATES.open(newline="") as f:
        grid = study.screen(csv.DictReader(f))
    cells, contrasts = {}, []
    for split in PLAN["splits"]:
        rng = np.random.default_rng(seed_for(BASE["seed"], "linear", split, "paired"))
        n = BASE["counts"][split]
        ix = rng.integers(n, size=(BASE["bootstrap"], n))
        for m in PLAN["methods"]:
            for i in PLAN["cases"]:
                key = i, split, m
                cells[key] = dict(method=m, design=BASE["cases"][i], split=split,
                                  **rate(values[key]), **resources(costs[key]))
            contrasts.append(dict(method=m, split=split, **difference(values[1, split, m], values[0, split, m], ix)))
    table = [overview(m, grid[m], cells) for m in PLAN["methods"]]
    output.mkdir(parents=True)
    receipt["tables"] = {}
    for filename, records in (("rates.csv", list(cells.values())), ("contrasts.csv", contrasts), ("overview.csv", table)):
        write(output / filename, records)
        receipt["tables"][filename] = digest(output / filename)
    receipt.update(both_upper_at_most_075=sum(bool(r["both_upper_at_most_075"]) for r in table),
                   failures=sum(r["failures"] for r in cells.values()))
    text = json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + "\n"
    (output / "summary.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("raw", "original", "output"):
        parser.add_argument(argument, type=Path)
    parser.add_argument("--screen", type=Path, help="Also check all v2.5.0 KCI trial answers")
    parser.add_argument("--archive", type=Path, help="Write a new deterministic trial archive")
    args = parser.parse_args()
    summarize(args.raw, args.original, args.output, args.archive, args.screen)
