"""Compare archived PC-Stable skeletons and fixed questions against stopping at HSIC."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path

import numpy as np

from extension import frequency_summary as prior, graph_marginal as marginal, graph_selector_scores as selector
from extension.frequency_scores import ALPHAS, METHODS, OMEGAS, base
from extension.frequency_summary import archive, compare, write
from extension.graph_selector_scores import queries
from extension.summarize_networks import digest, require


ROOT = marginal.ROOT
HSIC = "hsic_only"
SPLITS = ("training", "evaluation")


def screen(reference, search, nodes):
    marginal.match_hsic(reference, search, nodes)
    for i, j, _, p in search["trace"][:len(reference)]:
        require(all((p <= a) == (reference[i, j] <= a) for a in ALPHAS), "changed HSIC threshold decision")


def score(values, bank, alpha):
    """The skeleton uses all pairs. Fixed scores use only the prespecified subset."""
    declared = {pair for pair, p in values.items() if p <= alpha}
    nulls = {(i, j) for i, j, z, null in bank if null}
    edges = {(i, j) for i, j, z, null in bank if not null}
    require(nulls | edges <= values.keys() and len(nulls | edges) == len(bank), "changed questions")
    tp = len(declared & edges)
    return dict(retained=tp, fp=len(declared)-tp, adj_f1=2*tp/(len(edges)+len(declared)),
                null=len(nulls), null_completed=len(nulls), null_rejected=len(declared & nulls),
                edge=len(edges), edge_completed=len(edges), edge_rejected=tp)


def replay(raw, trials):
    """Capture the marginal pass while the original replay validates the whole trace."""
    values, samples, banks = {}, {}, {}

    def capture(read, emit, **kwargs):
        def observe(name):
            payload = read(name)
            r = archive.graph_payload(payload, int(name.split("/")[1].split(".")[0]))
            g, w = r["graph_id"], r["omega"]
            require(samples.setdefault((g, w), r["data_sha256"]) == r["data_sha256"], "different sample")
            if g not in banks:
                bank = queries.study.questions(r["nodes"], r["arcs"], g)
                banks[g] = r["arcs"], bank
            require(r["arcs"] == banks[g][0], "changed DAG")
            for search in r["searches"]:
                screen(values.setdefault((g, w), {}), search, r["nodes"])
            return payload

        return prior.transfer(observe, emit)

    original, _ = archive.verify_archive(raw, capture)
    require(len(values) == 216 and all(len(v) == 190 for v in values.values()), "missing marginal answers")
    for old, new in zip(trials, original, strict=True):
        require(old == {k: str(v) for k, v in new.items()}, "different original scores")
    tasks = list(base.layers.schedule(base.PLAN))
    graphs = [dict(graph_id=g, omega=w, alpha=a, **tasks[g], **score(values[g, w], banks[g][1], a))
              for g, w, a in product(range(len(tasks)), OMEGAS, ALPHAS)]
    return graphs, samples, tasks


def evaluate(evaluation, eval_draws):
    """The first column holds the point estimate, followed by shared graph draws."""
    return np.column_stack((evaluation.mean(axis=1), evaluation[:, eval_draws].mean(axis=2)))


def select(training, evaluation, train_draws, eval_draws):
    picks = np.r_[training.mean(axis=1).argmax(), training[:, train_draws].mean(axis=2).argmax(axis=0)]
    return picks, evaluate(evaluation, eval_draws)


def reselect(values, picks):
    return values[picks, np.arange(len(picks))]


def difference(row, field, values, jobs):
    row.update(queries.interval(field, values[0], values[1:]))
    jobs.append((row, field, values))


def bands(jobs):
    """Use the maximum across paired differences, repeating threshold choice inside draws."""
    values = np.array([v for _, _, v in jobs])
    draws, point = values[:, 1:], values[:, :1]
    active = np.ptp(draws, axis=1) > 64*np.finfo(float).eps
    se = draws.std(axis=1, ddof=1)
    half = np.zeros(len(jobs))
    if active.any():
        dev = (draws[active] - point[active])/se[active, None]
        half[active] = np.quantile(np.abs(dev).max(axis=0), .95)*se[active]
    for (row, field, v), d in zip(jobs, half, strict=True):
        row[field+"_simultaneous_lo"] = v[0]-d if d else None
        row[field+"_simultaneous_hi"] = v[0]+d if d else None


def search_scores(index, splits, published, frequencies):
    thresholds, comparisons, jobs = [], [], []
    (train, td), (test, ed) = splits

    def add(rule, method, alpha, baseline, left, right, repeated):
        row = dict(omega=w, rule=rule, method=method, alpha=alpha, hsic_alpha=baseline,
                   adj_f1=left[0], hsic_adj_f1=right[0])
        row.update(queries.interval("locked_difference", left[0]-right[0], left[1:]-right[1:]))
        difference(row, "difference", repeated, jobs)
        comparisons.append(row)

    for w in OMEGAS:
        for m in (HSIC, *(METHODS if w == .8 else selector.METHODS)):
            grid = ALPHAS if m in (HSIC, *METHODS) else marginal.ALPHA
            y = np.array([[index[w, m, a, g] for g in test] for a in grid])
            if grid == ALPHAS:
                x = np.array([[index[w, m, a, g] for g in train] for a in grid])
                picks, values = select(x, y, td, ed)
                for j, a in enumerate(grid):
                    count = int(sum(picks[1:] == j))
                    thresholds.append(dict(omega=w, method=m, alpha=a, training_adj_f1=x[j].mean(),
                                           adj_f1=values[j, 0], selected=int(j == picks[0]),
                                           count=count, frequency=count/len(td)))
                    if m != HSIC:
                        require(count == frequencies.pop((w, m, a)), "different training draws")
                if m == HSIC:
                    control, best, chosen = values, picks[0], reselect(values, picks)
                    continue
                prior_row = published.pop((w, m))
                require(float(prior_row["alpha"]) == grid[picks[0]] and
                        abs(float(prior_row["adj_f1"])-values[picks[0], 0]) < 1e-12, "changed selection")
                add("both_selected", m, grid[picks[0]], ALPHAS[best], values[picks[0]], control[best],
                    reselect(values, picks)-chosen)
            else:
                values = evaluate(y, ed)
            for a, row in zip(grid, values, strict=True):
                shared = control[ALPHAS.index(a)]
                add("shared", m, a, a, row, shared, row-shared)
                add("hsic_selected", m, a, ALPHAS[best], row, control[best], row-chosen)
    require(not published and not frequencies and len(comparisons) == 142, "missing comparisons")
    bands(jobs)
    return thresholds, comparisons


def query_scores(records, splits):
    rows, jobs = [], []
    for split, (ids, draws) in zip(SPLITS, splits, strict=True):
        for w in OMEGAS:
            for method in (HSIC, *(METHODS if w == .8 else selector.METHODS)):
                group = [records[g, w, method] for g in ids]
                row = dict(split=split, omega=w, method=method, alpha=.05, graphs=len(ids),
                           **{k: sum(r[k] for r in group) for k in selector.COUNTS})
                scores = [queries.score(r) for r in group]
                panel = {}
                for metric in selector.METRICS:
                    vector = np.asarray([r[metric] for r in scores])
                    panel[metric] = np.r_[vector.mean(), vector[draws].mean(axis=1)]
                    row.update(selector.interval(metric, vector, draws))
                    if method != HSIC:
                        difference(row, metric+"_difference", panel[metric]-baseline[metric], jobs)
                    else:
                        for suffix in ("", "_lo", "_hi", "_simultaneous_lo", "_simultaneous_hi"):
                            row[metric+"_difference"+suffix] = None
                if method == HSIC:
                    baseline = panel
                rows.append(row)
    require(len(jobs) == 132, "missing fixed-query comparisons")
    bands(jobs)
    return rows


def assemble(graphs, samples, tasks, table):
    ids = [[g for g, t in enumerate(tasks) if t["split"] == s] for s in SPLITS]
    splits = [(group, base.resamples(len(group)//2, j)) for j, group in enumerate(ids, 1)]
    require([len(v) for v in ids] == [24, 48] and all([tasks[g]["density"] for g in group] ==
            [d for d in base.PLAN["density"] for _ in range(len(group)//2)] for group in ids), "changed strata")
    hsic = {(r["omega"], r["alpha"], r["graph_id"]): r for r in graphs}
    index = {(w, HSIC, a, g): r["adj_f1"] for (w, a, g), r in hsic.items()}
    for folder in ("", "balanced", "cv", "settings"):
        for r in table(folder, "trials.csv"):
            if int(r.get("n", 256)) != 256:
                continue
            g, w, a, m = int(r["graph_id"]), float(r["omega"]), float(r["alpha"]), r["method"]
            ref = hsic[w, a, g]
            require(r["status"] == "ok" and (w, m, a, g) not in index and
                    all(r[k] == ref[k] for k in ("density", "split")) and
                    int(r["true_edges"]) == ref["edge"] and int(r["lost_at_0"]) == ref["edge"]-ref["retained"]
                    and int(r["retained"]) <= ref["retained"] and int(r["fp"]) <= ref["fp"]
                    and r.get("data_sha256", samples[g, w]) == samples[g, w], "unmatched PC search")
            index[w, m, a, g] = float(r["adj_f1"])
    require(len(index) == 1296+2592+1536, "wrong search count")
    records = {(g, w, HSIC): r for (w, a, g), r in hsic.items() if a == .05}
    for folder in ("selector", "queries"):
        for r in table(folder, "graphs.csv"):
            g, w, m = queries.key(r)
            if folder == "queries" and (w != .8 or m not in METHODS):
                continue
            ref = hsic[w, .05, g]
            counts = {k: int(r[k]) for k in selector.COUNTS}
            require((g, w, m) not in records and all(counts[c] == counts[c+"_completed"] == ref[c]
                    for c in ("null", "edge")) and r["split"] == ref["split"] and
                    (not r["adj_f1"] or float(r["adj_f1"]) == index[w, m, .05, g]), "unpaired fixed queries")
            records[g, w, m] = counts
    require(len(records) == 1800, "incomplete fixed queries")
    for r in table("settings/marginal", "graphs.csv"):
        if r["subset"] == "all":
            ref = hsic[float(r["omega"]), float(r["alpha"]), int(r["graph_id"])]
            require(int(r["hsic_ignore_z"]) == ref["null_rejected"], "different HSIC null results")
    selected = {(float(r["omega"]), r["method"]): r for r in table("", "selection.csv") if r["rule"] == "expanded"}
    counts = {(float(r["omega"]), r["method"], float(r["alpha"])): int(r["count"])
              for r in table("", "frequencies.csv") if r["rule"] == "expanded"}
    thresholds, comparisons = search_scores(index, splits, selected, counts)
    for r in table("../collider-baselines", "hsic.csv"):
        if r["model"] == "curved":
            group = [hsic[1.6, float(r["alpha"]), g] for g in ids[1]]
            require(abs(np.mean([v["adj_f1"] for v in group])-float(r["baseline_mean_f1"])) < 1e-12 and
                    all(sum(v[k] for v in group) == int(r[label]) for k, label in
                        (("retained", "baseline_tp"), ("fp", "baseline_fp"))), "changed historical HSIC scores")
    return dict(graphs=graphs, thresholds=thresholds, search=comparisons, queries=query_scores(records, splits))


def main(raw, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    pin = digest(raw)
    require(pin == queries.PLAN["frequency_archive"] == json.loads((ROOT/"summary.json").read_bytes())[
            "archive_sha256"], "wrong frequency archive")
    inputs, cache = {}, {}

    def table(folder, name):
        path = ROOT/folder/name
        if path not in cache:
            receipt = json.loads((path.parent/"summary.json").read_bytes())
            inputs[str(path.relative_to(ROOT))] = digest(path)
            require(inputs[str(path.relative_to(ROOT))] == receipt["tables"][name], "changed input table")
            with path.open(newline="") as stream:
                cache[path] = list(csv.DictReader(stream))
        return cache[path]

    graphs, samples, tasks = replay(raw, table("", "trials.csv"))
    tables = assemble(graphs, samples, tasks, table)
    output.mkdir(parents=True)
    for name, rows in tables.items():
        write(output/f"{name}.csv", rows)
    deps = (archive, base, prior, prior.study, prior.scores, prior.original, prior.original.independent,
            selector, queries, queries.study, marginal)
    receipt = dict(analysis=digest(Path(__file__)), archive_sha256=pin, inputs=inputs,
                   dependencies={m.__name__: digest(Path(m.__file__)) for m in deps},
                   new_ci_calls=0, bootstrap=4000, graphs=72, samples=len(samples), replayed_searches=2592,
                   unique_hsic_answers=len(samples)*190, search_comparisons=142, query_comparisons=132,
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 5, "missing HSIC outputs")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
