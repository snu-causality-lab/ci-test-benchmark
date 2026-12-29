"""Check the original skeleton counts and select on survival probabilities."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from extension import hsic_tail as study, large_hsic_summary as previous
from extension.hsic_reselect import KEYS, base, baseline
from extension.large_hsic_summary import archive, compare, digest, hsic_lower, original, prior, require, write

OLD = previous.FOLDER/"selected"


def transfer(read, emit, **kwargs):
    expected = OLD/"graphs.csv"
    pins = json.loads((OLD/"summary.json").read_bytes())
    require(digest(expected) == pins["tables"]["graphs.csv"], "changed earlier scores")
    with expected.open(newline="") as f:
        old = {(int(r["graph_id"]), float(r["alpha"])): r for r in csv.DictReader(f)}
    graphs, diagnostics, refs, previous_f1 = [], [], {}, []
    for i, task in enumerate(study.schedule()):
        name = f"hsic-tail/{i:04d}.json"
        payload = read(name)
        r = json.loads(payload)
        arcs, data = prior.regenerate(task)
        g, split = task["graph_id"], task["split"]
        truth = original.independent.targets(20, arcs)[0]
        values = r.pop("values")
        costs = {k: r.pop(k) for k in ("cpu_s", "wall_s", "rss_mib", "warnings")}
        require(r == study.metadata(task, data) and len(values) == 190 and
                all(np.isfinite(v) and v >= 0 for v in costs.values()), "different sample or measurement")
        for stat, shape, scale, a, b in values:
            require(study.tails(stat, shape, scale) == (a, b), "inconsistent tail calculation")
        j = (i*37) % 190
        require(study.original.marginal(data, g, study.PAIRS[j]) == values[j][3], "adapter mismatch")
        a, b = np.asarray(values)[:, 3:].T
        legacy = dict(zip(study.PAIRS, a, strict=True))
        direct = dict(zip(study.PAIRS, b, strict=True))
        zeros = b[a == 0]
        diffs = sum(int(np.count_nonzero((a <= t) != (b <= t))) for t in study.POSITIVE)
        meta = dict(graph_id=g, split=split, density=task["density"])
        diagnostics.append(dict(**meta, legacy_zeros=len(zeros), survival_zeros=int(sum(b == 0)),
                                min_at_zero=float(min(zeros)) if len(zeros) else None,
                                max_at_zero=float(max(zeros)) if len(zeros) else None,
                                changed_decisions=diffs, **costs))
        legacy_row = []
        for threshold in study.original.GRID:
            orig = old.pop((g, threshold))
            score = hsic_lower.score(legacy, truth, threshold)
            require(all(str(v) == orig[k] for k, v in {**meta, **score}.items()), "changed original graph score")
            legacy_row.append(score["adj_f1"])
        if split == "evaluation":
            refs[g] = dict(sample=r["data"], prefix=study.ng.data_digest(data[:256]))
            previous_f1.append(legacy_row)
        for t in study.GRID:
            graphs.append(dict(**meta, alpha=t, **hsic_lower.score(direct, truth, t)))
        emit(name, payload)
    require(not old and len(refs) == 48, "incomplete graph comparison")
    return graphs, diagnostics, previous.methods(refs, np.array(previous_f1).T)


def compare_grid(train, test, methods, grid, label):
    require(train.shape == (len(grid), 24) and test.shape == (len(grid), 48), "wrong grid dimensions")
    td, ed = base.resamples(12, 1), base.resamples(24, 2)
    picks, scores = baseline.select(train, test, td, ed)
    selected = baseline.reselect(scores, picks)
    counts = np.bincount(picks[1:], minlength=len(grid))
    training = baseline.evaluate(train, td)
    ties = (training == training.max(axis=0)).sum(axis=0)
    thresholds = [dict(grid=label, alpha=t, training_adj_f1=training[j, 0], evaluation_adj_f1=scores[j, 0],
                       selected=int(picks[0] == j), count=int(counts[j]), training_maximizers=int(ties[0]),
                       tied_draws=int(sum(ties[1:] > 1))) for j, t in enumerate(grid)]
    contrasts, jobs = [], []
    for (m, a), row in zip(KEYS, baseline.evaluate(np.stack([methods[k] for k in KEYS]), ed), strict=True):
        result = dict(grid=label, method=m, alpha=a, hsic_alpha=grid[picks[0]], adj_f1=row[0],
                      hsic_adj_f1=selected[0])
        baseline.difference(result, "difference", row-selected, jobs)
        contrasts.append(result)
    baseline.bands(jobs)
    return thresholds, contrasts


def analyze(graphs, methods):
    cells = {(r["graph_id"], r["alpha"]): r["adj_f1"] for r in graphs}
    require(len(cells) == len(graphs) == 72*len(study.GRID), "wrong score count")
    train, test = [], []
    for dest, split, n in ((train, "training", 12), (test, "evaluation", 24)):
        ids = sorted((r["graph_id"], r["density"]) for r in graphs if r["split"] == split
                     and r["alpha"] == study.GRID[0])
        require([d for _, d in ids] == [d for d in study.ng.PLAN["density"] for _ in range(n)], "wrong strata")
        dest.extend([[cells[g, t] for g, _ in ids] for t in study.GRID])
    thresholds, contrasts = [], []
    for label, grid in (("positive", study.POSITIVE), ("extended", study.GRID)):
        k = len(grid)
        t, c = compare_grid(np.asarray(train[:k]), np.asarray(test[:k]), methods, grid, label)
        thresholds.extend(t)
        contrasts.extend(c)
    return thresholds, contrasts


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh output")
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 72, "wrong trial list")
        graphs, diagnostics, methods = archive.pack_archive({"hsic-tail": raw}, pack, transfer)
    else:
        pack = raw
        graphs, diagnostics, methods = archive.verify_archive(pack, transfer)
    thresholds, contrasts = analyze(graphs, methods)
    output.mkdir(parents=True)
    for name, rows in (("thresholds", thresholds), ("contrasts", contrasts),
                       ("graphs", graphs), ("diagnostics", diagnostics)):
        write(output/f"{name}.csv", rows)
    counts = {k: sum(r[k] for r in diagnostics) for k in ("legacy_zeros", "survival_zeros", "changed_decisions")}
    record = dict(**counts, calls=13680, old_graphs=digest(OLD/"graphs.csv"), bootstrap=4000,
                  trials=digest(previous.FOLDER/"trials.csv"), repeated=72, source=study.size.source(),
                  backend=study.BACKEND, plan=digest(study.PLAN), worker=digest(Path(study.__file__)),
                  analysis=digest(Path(__file__)), archive_sha256=digest(pack),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (previous, baseline, base, hsic_lower)},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(record, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 5, "missing tables")
    print(record)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
