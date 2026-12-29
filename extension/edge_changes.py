"""Track individual edges through the original and shared-HSIC searches."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from extension import common_hsic_summary as hsic, paired_archive
from extension.common_hsic import BASE, PLAN, ng
from extension.summarize_networks import digest, require


def stage(r, pairs):
    require(r["status"] == "ok", "edge tracking needs complete searches")
    result = {tuple(e): "kept" for e in r["edges"]}
    for i, j, z in r["separators"]:
        require((i, j) not in result, "duplicate edge")
        result[i, j] = str(len(z))
    require(set(result) == pairs, "incomplete edge partition")
    return result


def score(tp, fp, true):
    return 2 * tp / (true + tp + fp)


def compare(old, new, truth, pairs):
    require(old["alpha"] == new["alpha"], "threshold changed")
    a, b = stage(old, pairs), stage(new, pairs)
    counts = Counter((e in truth, a[e], b[e]) for e in sorted(pairs))
    left, right = [set(map(tuple, r["edges"])) for r in (old, new)]
    tp0, tp1 = len(left & truth), len(right & truth)
    fp0, fp1 = len(left - truth), len(right - truth)
    f00, f10, f01, f11 = [score(t, f, len(truth)) for f, t in
                           ((fp0, tp0), (fp0, tp1), (fp1, tp0), (fp1, tp1))]
    return counts, dict(before_tp=tp0, after_tp=tp1, before_fp=fp0, after_fp=fp1,
                        gained_tp=len((right - left) & truth), lost_tp=len((left - right) & truth),
                        gained_fp=len((right - left) - truth), lost_fp=len((left - right) - truth),
                        before=f00, after=f11, delta=f11 - f00,
                        tp_first=f10 - f00, tp_last=f11 - f01,
                        fp_first=f01 - f00, fp_last=f11 - f10)


def collect(old, new):
    from itertools import combinations

    transitions, rows = defaultdict(Counter), defaultdict(list)
    for i, task in enumerate(ng.schedule()):
        if task["split"] != "evaluation":
            continue
        def read(folder):
            with gzip.open(folder / f"{i:04d}.json.gz") as f:
                return json.load(f)
        a = read(old)
        b = a if task["method"] == PLAN["marginal"] else read(new)
        require(a["data_sha256"] == b["data_sha256"] and a["arcs"] == b["arcs"], "different draws")
        truth, _ = hsic.independent.targets(task["nodes"], a["arcs"])
        pairs = set(combinations(range(task["nodes"]), 2))
        for left, right in zip(a["searches"], b["searches"], strict=True):
            key = task["model"], task["method"], left["alpha"]
            counts, record = compare(left, right, truth, pairs)
            transitions[key].update(counts)
            rows[key].append(record)
    return transitions, rows


def summarize(old, new, output):
    transitions, groups = collect(old, new)
    ix = hsic.scores.resamples(BASE["evaluation_per_density"], 2)
    with (hsic.RESULTS / "common-hsic/fixed.csv").open() as f:
        expected = {(r["model"], r["method"], float(r["alpha"])): float(r["adj_f1"]) for r in csv.DictReader(f)}
    require(groups.keys() == expected.keys(), "missing conditions")
    changes, stage_rows = [], []
    for key, rows in groups.items():
        require(len(rows) == ix.shape[1], "incomplete evaluation split")
        meta = dict(zip(("model", "method", "alpha"), key))
        item = dict(**meta, graphs=len(rows))
        for label in rows[0]:
            v = np.array([r[label] for r in rows])
            if label.endswith(("_tp", "_fp")):
                item[label] = int(v.sum())
            else:
                item[label] = v.mean()
                if label not in ("before", "after"):
                    item[label + "_lo"], item[label + "_hi"] = hsic.scores.comparison(v[ix].mean(axis=1))
        require(abs(item["after"] - expected[key]) < 1e-12, "F1 changed")
        changes.append(item)
        for (actual, before, after), n in sorted(transitions[key].items()):
            stage_rows.append(dict(**meta, true_edge=actual, original=before, shared_hsic=after, count=n))
    output.mkdir(parents=True)
    for name, rows in (("transitions", stage_rows), ("changes", changes)):
        with (output / (name + ".csv")).open("x", newline="") as f:
            w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for src, receipt, name in ((args.previous, hsic.ORIGINAL, "ci-paired-v2.3.0.tar.gz"),
                               (args.archive, hsic.RESULTS / "sign-dimensions", "common-hsic-v2.7.0.tar.gz")):
        pins = {fn: key for key, fn in (s.split() for s in (receipt / "SHA256SUMS").read_text().splitlines())}
        require(digest(src) == pins[name], "wrong source archive")
    with TemporaryDirectory() as tmp:
        old, new = Path(tmp) / "old", Path(tmp) / "new"
        paired_archive.verify(args.previous, old, hsic.RESULTS)
        paired_archive.verify_archive(args.archive, hsic.transfer, new)
        summarize(old / "graph-raw", new / "hsic", args.output)


if __name__ == "__main__":
    main()
