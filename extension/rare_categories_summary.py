"""Reconstruct each input, verify the pairing and bound changes over scheduled attempts."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.special import softmax

from extension import rare_categories as study, rare_bounds, paired_archive
from extension.rare_categories import check, data_digest, digest, seed_for
from extension.kci_dimension_summary import write
from extension.replay_selection import compare


def reconstruct(design, split, rep):
    rng = np.random.default_rng(seed_for(study.SEED, "data", split, rep))
    z, uniform = rng.standard_normal(256), rng.random(256)
    p = [.9, .08, .02] if design == "rare" else [1/3]*3
    category = (uniform[:, None] >= np.cumsum(p)[:2]).sum(axis=1)
    level = np.choose(category, [-.8, .15, 1.])
    loc = .7*np.sin(z)+.6*level
    scale = np.exp(.25*level+.15*np.tanh(z))
    x = rng.normal(loc, scale)
    strength = .8 if split == "alternative" else 0.
    value = 1-2*np.exp(-((x-loc)/scale)**2)
    logits = np.column_stack([np.zeros(256), .4*np.sin(z)+.6*level+strength*value,
                              -.3+.35*z-.55*level-.65*strength*value])
    cuts = softmax(logits, axis=1).cumsum(axis=1)[:, :2]
    y = (rng.random(256)[:, None] > cuts).sum(axis=1)
    return x, y, np.column_stack([z, category])


def transfer(read, emit, **kwargs):
    calls, probes, seen = defaultdict(list), 0, {}
    versions = study.metadata()
    for index, (method, split, start) in enumerate(study.schedule()):
        name = f"rare/{index:04d}.json"
        payload = read(name)
        block = json.loads(payload)
        rows = block.pop("calls")
        check(block == dict(method=method, split=split, start=start, **versions) and len(rows) == 400,
              "wrong block or source")
        for pos, r in enumerate(rows):
            j = start+pos//4
            n, design = r["n"], r["design"]
            key = seed_for(study.SEED, method, split, j)
            check(r["key"] == key and r["rep"] == j and (n, design) in study.CELLS, "unpaired trial")
            data = tuple(a[:n] for a in reconstruct(design, split, j))
            h = data_digest(*data)
            cell = split, j, n, design
            check(r["data_sha256"] == h and seen.setdefault(cell, h) == h, "input mismatch")
            if method == "mixcit_analytic":
                # Two real-valued coordinates plus an intercept, excluding the target row.
                small = np.unique(data[2][:, 1], return_counts=True)[1].min() < 4
                check(small == (r["status"] == "small_stratum"), "unexplained stratum failure")
            entries = calls[method, split, n, design]
            check(len(entries) == j and r["status"] in {"ok", *study.REASONS.values(), *study.base.FAILURES},
                  "invalid response or replicate")
            entries.append(r)
            if j == 0:
                again = study.trial(method, data, key)
                check(again["status"] == r["status"] and
                      (r["status"] != "ok" or (abs(r["p"]-again["p"]) < 1e-8 and
                                               (r["p"] <= .05) == (again["p"] <= .05))), "repeat failed")
                probes += 1
        emit(name, payload)
    check(len(seen) == 3200 and probes == 48, "incomplete samples")
    return calls, probes


def summarize(raw, output, pack=None, verify_dir=None):
    check(not output.exists() and not output.is_symlink(), "use fresh output")
    if pack is not None:
        check(len(list(raw.iterdir())) == 48 and verify_dir is None, "wrong block list")
        calls, probes = paired_archive.pack_archive({"rare": raw}, pack, transfer)
    else:
        pack = raw
        calls, probes = paired_archive.verify_archive(pack, transfer)
    rates, paired = rare_bounds.analyze(calls)
    output.mkdir(parents=True)
    write(output/"rates.csv", rates)
    write(output/"contrasts.csv", paired)
    receipt = dict(**study.metadata(), analysis=digest(Path(__file__)), bounds=digest(Path(rare_bounds.__file__)),
                   archive_sha256=digest(pack), repeats=probes, calls=sum(map(len, calls.values())),
                   failed=sum(r["failures"] for r in rates), probabilities=rare_bounds.PROBABILITIES,
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 3, "missing outputs")
    print(receipt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
