"""Check the marginal swap against the original ordered traces and score paired DAGs."""

import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from extension import check_nonlinear_graphs as independent, common_hsic as experiment
from extension import nonlinear_graphs_summary as scores, paired_archive
from extension.common_hsic import BASE, PLAN, ng
from extension.summarize_networks import digest, require


RESULTS = ng.layers.ROOT / "results"
ORIGINAL = RESULTS / "nonlinear-graphs"
METRICS = ("adj_f1", "collider_f1")


def transfer(read, write, *, packing=False, results=None):
    source, manifest = experiment.source(), digest(experiment.MANIFEST)
    for i, task in experiment.schedule():
        name = f"hsic/{i:04d}.json.gz"
        data = read(name)
        paired_archive.graph_data(data, i, task, source, manifest)
        write(name, data)


def check_swap(old, new, kci):
    def index(row, zero):
        return {(i, j, tuple(z)): p for i, j, z, p in row["trace"] if (len(z) == 0) == zero and p is not None}

    def same(a, b):
        for key in a.keys() & b.keys():
            p, q = a[key], b[key]
            require(abs(p - q) <= 1e-12 and (p > new["alpha"]) == (q > new["alpha"]),
                    f"changed p-value on {key}")
        return len(a.keys() & b.keys())

    require(new["alpha"] == kci["alpha"] == old["alpha"], "changed test threshold")
    reference, actual = index(kci, True), index(new, True)
    require(actual.keys() <= reference.keys() and (new["status"] != "ok" or actual.keys() == reference.keys()),
            "wrong marginal queries")
    return same(reference, actual), same(index(old, False), index(new, False))


def trial(meta, r, truth, shared):
    record = independent.replay(r, meta["nodes"], BASE["depth"], BASE["queries_per_search"], truth, shared)
    correct = len(truth[0] & set(map(tuple, r.get("edges", []))))
    losses = Counter(len(z) for i, j, z in r.get("separators", []) if (i, j) in truth[0])
    if r["status"] == "ok":
        require(correct + sum(losses.values()) == len(truth[0]), "inconsistent true edge count")
    return dict(**meta, alpha=r["alpha"], **record, true_edges=len(truth[0]), retained=correct,
                **{f"lost_at_{k}": losses[k] for k in range(BASE["depth"] + 1)},
                **{k: r[k] for k in ("cpu_s", "wall_s", "rss_mib", "warning_count")})


def extract(previous, raw):
    tasks = list(ng.schedule())
    original, common = [], []
    counts = Counter()
    width = len(BASE["methods"])
    require(BASE["methods"][-1] == PLAN["marginal"], "unexpected KCI location")
    for start in range(0, len(tasks), width):
        def read(folder, i):
            with gzip.open(folder / f"{i:04d}.json.gz") as f:
                return json.load(f)
        kci = read(previous, start + width - 1)
        truth = independent.targets(kci["nodes"], kci["arcs"])
        for i in range(start, start + width):
            task = tasks[i]
            unchanged = task["method"] == PLAN["marginal"]
            before = read(previous, i)
            after = before if unchanged else read(raw, i)
            for r in (before, after):
                require(r["arcs"] == kci["arcs"] and r["data_sha256"] == kci["data_sha256"], "different sample")
            old_shared, new_shared = {}, {}
            for old, new, ref in zip(before["searches"], after["searches"], kci["searches"], strict=True):
                original.append(trial(task, old, truth, old_shared))
                common.append(trial(task, new, truth, new_shared))
                if not unchanged:
                    marginal, conditional = check_swap(old, new, ref)
                    counts.update(marginal=marginal, conditional_overlap=conditional,
                                  new_searches=1, new_calls=len(new["trace"]))
    return original, common, counts


def analyze(original, common):
    def evaluate(rows, model, m, alphas):
        matrix = []
        for split in ("training", "evaluation"):
            block = []
            for a in alphas:
                group = [r for r in rows if (r["model"], r["method"], r["alpha"], r["split"]) == (model, m, a, split)]
                block.append([[r[k] for k in METRICS] for r in group])
            matrix.append(np.array(block))
        return scores.evaluate(matrix, alphas, None, train, test, tune=len(alphas) > 1)

    train = scores.resamples(BASE["training_per_density"], 1)
    test = scores.resamples(BASE["evaluation_per_density"], 2)
    contrasts = []
    for model in BASE["models"]:
        for alphas in [[a] for a in BASE["alphas"]] + [BASE["alphas"]]:
            kci = evaluate(original, model, PLAN["marginal"], alphas)
            for method in PLAN["rerun"]:
                old, new = (evaluate(rows, model, method, alphas) for rows in (original, common))
                for j, metric in enumerate(METRICS):
                    def paired(a, b):
                        return np.r_[a[0][metric] - b[0][metric], a[2][:, j] - b[2][:, j]]
                    change, initial = paired(new, old), paired(kci, old)
                    row = dict(model=model, method=method, metric=metric,
                               rule="selected" if len(alphas) > 1 else "fixed",
                               alpha_old=old[0]["alpha"], alpha_hsic=new[0]["alpha"], alpha_kci=kci[0]["alpha"],
                               original=old[0][metric], common=new[0][metric], kci=kci[0][metric])
                    for name, v in (("change", change), ("remaining", paired(kci, new)),
                                    ("change_minus_half", change - initial / 2)):
                        row[name] = v[0]
                        row[name + "_lo"], row[name + "_hi"] = scores.comparison(v[1:])
                    contrasts.append(row)
    return contrasts


def summarize(previous, raw, out):
    original, common, counts = extract(previous, raw)
    with (ORIGINAL / "trials.csv").open() as stream:
        for row, ref in zip(original, csv.DictReader(stream), strict=True):
            require(all(str(row[k]) == ref[k] for k in ("graph_id", "model", "method", "alpha", *METRICS)),
                    "original trial changed")
    fixed, selected = scores.summarize(common)
    pairs = analyze(original, common)
    losses = []
    for label, data in (("original", original), ("hsic", common)):
        for row in fixed:
            subset = [r for r in data if r["split"] == "evaluation" and
                      all(r[k] == row[k] for k in ("model", "method", "alpha"))]
            losses.append(dict(step=label, model=row["model"], method=row["method"], alpha=row["alpha"],
                               completed=sum(r["status"] == "ok" for r in subset),
                               **{k: sum(r[k] for r in subset) for k in ("true_edges", "retained",
                                  "lost_at_0", "lost_at_1", "lost_at_2", "lost_at_3")}))
    out.mkdir(parents=True)
    tables = {}
    for name, rows in (("trials", common), ("fixed", fixed), ("selection", selected),
                       ("contrasts", pairs), ("edge-losses", losses)):
        path = out / (name + ".csv")
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        tables[path.name] = digest(path)
    record = dict(**counts, tables=tables, original_trials=len(original), source=experiment.source(),
                  summary=digest(Path(__file__)), manifest=digest(experiment.MANIFEST),
                  statuses=Counter(r["status"] for r in common if r["method"] != PLAN["marginal"]))
    (out / "summary.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print(record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="ci-paired-v2.3.0.tar.gz")
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path, help="build archive from runner output before replay")
    args = parser.parse_args()
    require(digest(args.previous) == (ORIGINAL / "SHA256SUMS").read_text().split()[0], "wrong prior archive")
    if args.pack:
        paired_archive.pack_archive({"hsic": args.pack}, args.archive, transfer)
    with TemporaryDirectory() as tmp:
        old, new = Path(tmp) / "old", Path(tmp) / "new"
        paired_archive.verify(args.previous, old, RESULTS)
        paired_archive.verify_archive(args.archive, transfer, new)
        summarize(old / "graph-raw", new / "hsic", args.output)


if __name__ == "__main__":
    main()
