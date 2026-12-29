"""Check nested observations and compare paired rejection at two sample sizes."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from extension import paired_archive as archive, paired_grid_summary as grid, size_sign as study
from extension.challenge import check
from extension.check_challenge import matrix_digest
from extension.check_kci_controls import observations
from extension.equal_tuning_summary import probes
from extension.kci_conservative_summary import rate
from extension.kci_dimension import digest
from extension.kci_dimension_summary import resources, write
from extension.replay_selection import compare
from extension.sign_extension_check import entropy
from extension.sign_extension_summary import contrast
from extension.size_sign import PLAN

N = PLAN["pairs"]


def reconstruct(i, r, d):
    design = PLAN["cases"][i]
    old = observations(study.prior.draws.prior.signs.PLAN, design, "null", r)
    spec = dict(n=PLAN["n"] - PLAN["prefix"], dz=100, seed=PLAN["append_seed"])
    extra = observations(spec, design, "null", r)
    data = tuple(np.concatenate([a, b], axis=0) for a, b in zip(old, extra))
    return (data[0], data[1], data[2][:, :d].copy()), matrix_digest((*old[:2], old[2][:, :d].copy()))


def seed(m, r):
    family = study.prior.grid.SETTINGS[m][0]
    return entropy(study.prior.PLAN["seed"], study.prior.SEEDS[family], "linear", PLAN["prefix"], "null", r)


def check_row(row, expected, samples):
    m, r, i, key, first, hashed, p, status, wall, cpu, rss, warned, convergence = row
    check((m, r, i) in expected and all(type(j) is int for j in (r, i, key, warned, convergence)),
          "repeated or invalid key")
    expected.remove((m, r, i))
    check((hashed, first) == samples[i, r] and key == seed(m, r), "unexpected observations or random seed")
    cost = (wall, cpu, rss, warned, convergence)
    check(np.isfinite(cost).all() and min(cost) >= 0 and warned >= convergence, "invalid resource data")
    check((status == "ok" and type(p) is float and 0 <= p <= 1) or
          (status in archive.ERRORS and p is None), "invalid trial")
    return m, r, i, p if p is not None else np.nan, cost


def transfer(read, emit, *, packing=False, results=None):
    values = {(d, i, m): np.full(N, np.nan) for d in PLAN["dimensions"] for i in (0, 1) for m in PLAN["methods"]}
    costs, numerical = defaultdict(list), {}
    code = study.source()
    for index, (d, start) in enumerate(study.schedule()):
        name = f"size-sign/{index:04d}.json"
        payload = read(name)
        block = json.loads(payload)
        reps = range(start, start + PLAN["block"])
        trials = block["trials"]
        meta = dict(index=index, task=[d, start], source=code, versions=study.prior.grid.PLAN["versions"])
        check(json.dumps(dict(**meta, trials=trials), allow_nan=False).encode() == payload, "different block")
        samples = {}
        for i in (0, 1):
            for r in reps:
                data, prefix = reconstruct(i, r, d)
                samples[i, r] = matrix_digest(data), prefix
                if r == 0:
                    for m, p, tol in probes(data, seed("rcot_25", r)):
                        if m in PLAN["methods"]:
                            numerical[d, i, m] = p, tol
        pending = {(m, r, i) for m in PLAN["methods"] for i in (0, 1) for r in reps}
        for row in trials:
            m, r, i, p, cost = check_row(row, pending, samples)
            values[d, i, m][r] = p
            costs[d, i, m].append(cost)
        check(not pending, "missing observations")
        emit(name, payload)
    check(len(numerical) == 24, "incomplete probe set")
    checked = 0
    for key, (p, tol) in numerical.items():
        if np.isfinite(values[key][0]):
            grid.compare_p(values[key][0], p, PLAN["alpha"], tol, key)
            checked += 1
    return values, costs, checked


def analyze(small, large, costs):
    rng = np.random.default_rng(entropy(study.prior.PLAN["seed"], "linear", "null", "paired"))
    ix = rng.integers(N, size=(PLAN["bootstrap"], N))
    rates, pairs = [], []
    for d in PLAN["dimensions"]:
        for m in PLAN["methods"]:
            before = [small[d, i, m] for i in (1, 0)]
            after = [large[d, i, m] for i in (1, 0)]
            for i, design in enumerate(PLAN["cases"]):
                values = large[d, i, m]
                cell = rate(values)
                bounds = (None, None) if cell["failures"] else binomtest(cell["rejections"], N).proportion_ci(
                    confidence_level=1-.05/24)
                rates.append(dict(dz=d, method=m, design=design, n=PLAN["n"], **cell, simultaneous_lo=bounds[0],
                                  simultaneous_hi=bounds[1], **resources(costs[d, i, m])))
            for key, data in (("original", before), ("extended", after), ("change", after + before)):
                pairs.append(dict(dz=d, method=m, contrast=key, pairs=N, **contrast(data, ix)))
    return rates, pairs


def main(raw, prior, output, pack=None, verify_dir=None):
    check(not output.exists() and not output.is_symlink(), "choose new output directory")
    check(digest(prior) == PLAN["reference_archive"], "wrong earlier grid")
    small, _, _ = archive.verify_archive(prior, grid.transfer)
    if pack is None:
        if verify_dir is not None:
            check(digest(raw) == json.loads((verify_dir/"summary.json").read_text())["archive_sha256"], "wrong archive")
        values, costs, checked = archive.verify_archive(raw, transfer)
        pack = raw
    else:
        check(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "invalid pack request")
        values, costs, checked = archive.pack_archive({"size-sign": raw}, pack, transfer)
    rates, pairs = analyze(small, values, costs)
    output.mkdir(parents=True)
    write(output/"rates.csv", rates)
    write(output/"contrasts.csv", pairs)
    receipt = dict(archive_sha256=digest(pack), reference=digest(prior), manifest=digest(study.MANIFEST),
                   source=study.source(), summary=digest(Path(__file__)), probes=checked,
                   trials=sum(c["scheduled"] for c in rates), failures=sum(c["failures"] for c in rates),
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 3, "missing size comparison")
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("prior", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
