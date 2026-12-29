"""Decompose the paired GCM rejection change by crossing signs with fitted penalties."""
import argparse
import json
from pathlib import Path

import numpy as np

from extension import fresh_sign_summary as original
from extension.fresh_sign_summary import (CASES, PAIRS, BOOTSTRAP, check, compare, cv, digest,
                                          kci_dimension_summary, paired_archive, study)

PUBLISHED = study.ROOT/"results/paired-grid/cv/fresh"
LABELS = ("observed", "hold_cancellation", "hold_reinforcement", "retuning")


def effects(d):
    """Rows index data, columns the sign used to choose Y's penalty."""
    first, second = d[1]-d[0]
    total = d[1, 1]-d[0, 0]
    return total, first, second, total-(first+second)/2


def cross(rep, trials):
    calls = [trials[rep, i, "gcm_cv"] for i in range(2)]
    check(all(c["status"] == "ok" for c in calls) and calls[0]["choices"][0] == calls[1]["choices"][0],
          "need complete pairs and common X penalty")
    answers, d = [], np.empty((2, 2), dtype=int)
    for i, case in enumerate(CASES):
        x, y, z = study.draw(i, rep)
        for j, call in enumerate(calls):
            indices = [cv.PENALTIES.index(k) for k in call["choices"]]
            p = cv.refit(z, np.column_stack([x, y]), indices)
            check(0 <= p <= 1, "invalid refit")
            d[i, j] = int(p <= .05)
            if i == j:
                check(abs(p-call["p"]) < 1e-9 and d[i, j] == (call["p"] <= .05),
                      "original p-value or decision changed")
            answers.append(dict(pair=rep, data=case, penalty_source=CASES[j],
                                penalty_x=call["choices"][0], penalty_y=call["choices"][1],
                                p=p, reject=int(d[i, j])))
    if calls[0]["choices"] == calls[1]["choices"]:
        check(np.array_equal(d[:, 0], d[:, 1]), "inconsistent identical fits")
    return answers, effects(d)


def summarize(raw, output, verify_dir=None):
    receipt = json.loads((PUBLISHED/"summary.json").read_bytes())
    check(digest(raw) == receipt["archive_sha256"] and digest(Path(original.__file__)) == receipt["analysis"],
          "different archive or original analysis")
    check(not output.exists() and not output.is_symlink(), "choose a new output directory")
    records, _ = paired_archive.verify_archive(raw, original.transfer)
    fits, changes = [], []
    for rep in range(PAIRS):
        rows, change = cross(rep, records)
        fits.extend(rows)
        changes.append(change)
    d = np.array([r["reject"] for r in fits]).reshape(PAIRS, 2, 2)
    table = d.sum(axis=0)
    check(tuple(table.diagonal()) == (107, 343), "different archived rates")
    delta = np.asarray(changes)
    rng = np.random.default_rng(study.BOOT)
    draws = rng.integers(PAIRS, size=(BOOTSTRAP, PAIRS))
    results = []
    for label, v in zip(LABELS, delta.T, strict=True):
        lo, hi = np.quantile(v[draws].mean(axis=1), [.025, .975])
        results.append(dict(contrast=label, mean=v.mean(), lo=lo, hi=hi,
                            positive=int(sum(v > 0)), negative=int(sum(v < 0))))
    output.mkdir(parents=True)
    kci_dimension_summary.write(output/"changes.csv", results)
    kci_dimension_summary.write(output/"rates.csv",
        [dict(data=case, penalty_source=source, pairs=PAIRS, rejected=int(table[i, j]),
              rate=table[i, j]/PAIRS, decisions_changed=int(sum(d[:, i, i] != d[:, i, j])))
         for i, case in enumerate(CASES) for j, source in enumerate(CASES)])
    check(len(fits) == 4*PAIRS, "incomplete fits")
    report = dict(archive_sha256=digest(raw), analysis=digest(Path(__file__)), original=receipt["analysis"],
                  refits=len(fits), original_checks=2*PAIRS, bootstrap=BOOTSTRAP, pairs=PAIRS,
                  changed_y=sum(fits[i]["penalty_y"] != fits[i+1]["penalty_y"] for i in range(0, len(fits), 4)),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        check(compare(verify_dir, output) == 3, "incomplete outputs")
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
