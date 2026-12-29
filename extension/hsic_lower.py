"""Explore lower HSIC thresholds and repeat paired adjacency F1 comparisons."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path

import numpy as np

from extension import hsic_baseline as earlier
from extension.hsic_baseline import ALPHAS, HSIC, METHODS, OMEGAS, ROOT, archive, base, compare, prior, write
from extension.summarize_networks import digest, require


# The zero endpoint retains only numerical zeros in the recorded p-values.
LOWER = (.005, .002, .001, .0005, .0002, .0001, 1e-5, 1e-6, 1e-8, 1e-10, 0.)


def grid(method):
    require(method in (HSIC, *METHODS), "wrong method")
    return ALPHAS + LOWER if method == HSIC else ALPHAS


def screen(reference, search, nodes):
    earlier.screen(reference, search, nodes)
    for i, j, _, p in search["trace"][:len(reference)]:
        require(all((p <= a) == (reference[i, j] <= a) for a in LOWER), "different lower HSIC decision")


def score(values, truth, alpha):
    declared = {pair for pair, p in values.items() if p <= alpha}
    tp = len(declared & truth)
    return dict(true_edges=len(truth), retained=tp, fp=len(declared)-tp,
                adj_f1=2*tp/(len(declared)+len(truth)))


def replay(raw, published):
    """Verify the full frequency traces and recover one marginal answer per pair."""
    samples, targets = {}, {}

    def capture(read, emit, **kwargs):
        def observe(name):
            payload = read(name)
            record = archive.graph_payload(payload, int(name.split("/")[1].split(".")[0]))
            g, w = record["graph_id"], record["omega"]
            truth = {tuple(sorted((i, j))) for i, j, _ in record["arcs"]}
            require(targets.setdefault(g, truth) == truth, "changed skeleton")
            for search in record["searches"]:
                screen(samples.setdefault((g, w), {}), search, record["nodes"])
            return payload
        return prior.transfer(observe, emit)

    searches, _ = archive.verify_archive(raw, capture)
    require(len(searches) == 2592 and len(samples) == 216 and all(len(v) == 190 for v in samples.values()),
            "incomplete HSIC records")
    tasks = list(base.layers.schedule(base.PLAN))
    old = {(int(r["graph_id"]), float(r["omega"]), float(r["alpha"])): r for r in published}
    require(len(old) == len(published) == 1296, "incomplete historical baseline")
    rows = []
    for g, w, a in product(range(len(tasks)), OMEGAS, grid(HSIC)):
        row = dict(graph_id=g, omega=w, alpha=a, **tasks[g], **score(samples[g, w], targets[g], a))
        if a in ALPHAS:
            ref = old.pop((g, w, a))
            require(all(str(v) == ref["edge" if k == "true_edges" else k] for k, v in row.items()),
                    "changed baseline score")
        rows.append(row)
    require(not old, "unmatched baseline")
    return tasks, rows, searches


def aggregate(rows):
    truth, tp, fp = (sum(r[k] for r in rows) for k in ("true_edges", "retained", "fp"))
    return dict(graphs=len(rows), true_edges=truth, tp=tp, fp=fp, fn=truth-tp,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/truth,
                adj_f1=np.mean([r["adj_f1"] for r in rows]))


def choose(train, test, train_draws, test_draws):
    """Retain the original ordering for exact ties in training mean F1."""
    means = earlier.evaluate(train, train_draws)
    picks = means.argmax(axis=0)
    ties = (means == means.max(axis=0)).sum(axis=0)
    evaluation = earlier.evaluate(test, test_draws)
    return picks, ties, evaluation[picks[0]], earlier.reselect(evaluation, picks)


def analyze(tasks, graphs, searches, published):
    ids, draws = [], []
    for j, split in enumerate(earlier.SPLITS, 1):
        group = [g for g, task in enumerate(tasks) if task["split"] == split]
        n = base.PLAN[split+"_per_density"]
        require([tasks[g]["density"] for g in group] == [d for d in base.PLAN["density"] for _ in range(n)],
                "incorrect strata")
        ids.append(group)
        draws.append(base.resamples(n, j))
        require(draws[-1].shape == (4000, len(group)), "wrong resampling schedule")
    index = {(r["omega"], r.get("method", HSIC), r["alpha"], r["graph_id"]): r for r in graphs+searches}
    ref = {(float(r["omega"]), r["method"], float(r["alpha"])): r for r in published}
    require(len(index) == len(graphs)+len(searches) == 6264 and len(ref) == len(published) == 54,
            "incorrect grid coverage")
    thresholds, comparisons, locked, repeated = [], [], [], []
    for w, m in product(OMEGAS, (HSIC, *METHODS)):
        alphas = grid(m)
        cells = [[[index.pop((w, m, a, g)) for g in group] for a in alphas] for group in ids]
        x, y = (np.array([[r["adj_f1"] for r in cell] for cell in split]) for split in cells)
        picks, ties, fixed, selected = choose(x, y, *draws)
        original = picks if m != HSIC else choose(x[:len(ALPHAS)], y[:len(ALPHAS)], *draws)[0]
        for j, a in enumerate(alphas):
            counts = int(np.sum(picks[1:] == j))
            if a in ALPHAS:
                previous = ref.pop((w, m, a))
                require(int(previous["selected"]) == int(original[0] == j) and
                        int(previous["count"]) == np.sum(original[1:] == j) and
                        abs(float(previous["training_adj_f1"])-x[j].mean()) < 1e-12 and
                        abs(float(previous["adj_f1"])-y[j].mean()) < 1e-12, "different original selection")
            row = dict(omega=w, method=m, alpha=a, selected=int(j == picks[0]), count=counts,
                       frequency=counts/len(draws[0]), numerical_zeros_only=int(a == 0.),
                       training_maximizers=int(ties[0]), tied_draws=int(np.sum(ties[1:] > 1)))
            for split, group in zip(earlier.SPLITS, cells, strict=True):
                row.update({split+"_"+k: v for k, v in aggregate(group[j]).items()})
            thresholds.append(row)
        if m == HSIC:
            control = alphas[picks[0]], fixed, selected
            continue
        a, baseline, reselected = control
        row = dict(omega=w, method=m, alpha=alphas[picks[0]], hsic_alpha=a,
                   adj_f1=fixed[0], hsic_adj_f1=baseline[0])
        earlier.difference(row, "difference", selected-reselected, repeated)
        earlier.difference(row, "locked_difference", fixed-baseline, locked)
        comparisons.append(row)
    require(not index and not ref and len(comparisons) == 6 and len(thresholds) == 87, "incomplete analysis")
    earlier.bands(repeated)
    earlier.bands(locked)
    return dict(graphs=[r for r in graphs if r["alpha"] in LOWER], thresholds=thresholds, search=comparisons)


def main(raw, output, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    directory = ROOT/"baseline"
    previous = json.loads((directory/"summary.json").read_bytes())
    require(digest(raw) == previous["archive_sha256"] == earlier.queries.PLAN["frequency_archive"],
            "wrong frequency archive")
    require(digest(Path(earlier.__file__)) == previous["analysis"], "changed baseline source")

    def table(name):
        path = directory/name
        require(digest(path) == previous["tables"][name], "changed baseline table")
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    tables = analyze(*replay(raw, table("graphs.csv")), table("thresholds.csv"))
    output.mkdir(parents=True)
    for name, rows in tables.items():
        write(output/f"{name}.csv", rows)
    deps = (earlier, earlier.marginal, base, prior, prior.study, prior.original, prior.original.independent, archive)
    zeros = sum(r["retained"]+r["fp"] for r in tables["graphs"] if r["alpha"] == 0.)
    report = dict(archive_sha256=previous["archive_sha256"], analysis=digest(Path(__file__)),
                  baseline=digest(directory/"summary.json"), original_thresholds=ALPHAS, added_for_hsic=LOWER,
                  training=24, evaluation=48, unique_hsic_answers=41040, original_scores_verified=1296,
                  numerical_zero_answers=zeros, new_ci_calls=0, bootstrap=4000, comparisons=6,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in deps},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing lower-grid outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
