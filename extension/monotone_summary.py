"""Replay the monotone graph study and reselect configurations in paired graph resamples."""
import argparse
from collections import Counter, defaultdict
import json
from math import erfc, sqrt, tanh
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist

from extension import cv_graph_summary as replay, frequency_scores, graph_queries_summary as queries
from extension import graph_selector_summary as original, graph_selector_scores as scores
from extension import graph_settings_summary as earlier, monotone_graph as study, paired_archive as archive
from extension import kci_dimension_summary as tables_io, replay_selection
from extension.monotone_graph import ALPHA, METHODS, PLAN, SUBSET, ng, prior, settings
from extension.summarize_networks import digest, require


def regenerate(task):
    """Subtract the signed effects using scalar tanh and recover the original noise columns."""
    arcs, data = study.population(task)
    graph, noise = np.random.SeedSequence([PLAN["seed"], task["graph_id"]]).spawn(2)
    labels = np.random.default_rng(graph).permutation(task["nodes"])
    expected = np.random.default_rng(noise).standard_normal((PLAN["n"], task["nodes"]))
    residuals = data.copy()
    for i, j, w in reversed(arcs):
        residuals[:, j] -= w*np.fromiter(map(tanh, data[:, i]), float)
    require(np.allclose(residuals[:, labels], expected, rtol=0, atol=5e-15), "changed innovations")
    return list(map(list, arcs)), data


def probe(method, data, gid, q, p):
    """Compare against backend calls, an augmented kernel solve or independent moments."""
    from causallearn.utils.KCI.KCI import KCI_CInd, KCI_UInd

    a, b, z, _ = q
    x, y = data[:, [a]], data[:, [b]]
    if not z:
        expected = KCI_UInd(est_width="empirical", approx=True).compute_pvalue(x, y)[0]
    elif method == "kci_causal_learn":
        kci = KCI_CInd(est_width="empirical", approx=True, use_gp=False)
        expected = kci.compute_pvalue(x, y, data[:, z])[0]
    elif method == "gcm_krr":
        zmat = data[:, z]
        design = zmat/zmat.std(axis=0)
        distance = cdist(design, design, "sqeuclidean")
        gram = np.exp(-distance/(2*np.median(distance[distance > 0])))
        n = len(data)
        system = np.ones((n+1, n+1))
        system[n, n] = 0.
        system[:n, :n] = gram + n*.001*np.eye(n)
        weights = np.linalg.solve(system, np.vstack([np.hstack([x, y]), [0., 0.]]))
        products = weights[:-1].prod(axis=1)
        expected = erfc(abs(products.mean())*sqrt(n/2)/products.std())
    else:
        return original.probe(method, data, gid, q, p)
    replay.compare_p(p, expected, ALPHA, 1e-7, (method, gid, a, b, z))


def training_row(meta, calls, bank, arcs, data, checks, errors):
    gid, method = study.stream(meta["graph_id"]), meta["method"]
    counts = dict.fromkeys(scores.COUNTS, 0)
    parents = defaultdict(set)
    for i, j, _ in arcs:
        parents[j].add(i)
    checked = set()
    for q, r in zip(bank, calls, strict=True):
        a, b, z, null = q
        if method in prior.PLAN["paired_reference"]:
            queries.validate(r, q, {})
        else:
            common = tuple(sorted(parents[a] & parents[b]))
            original.validate(r, (a, b, z, common), null, method)
        original.tally(counts, r)
        checks["training_calls"] += 1
        if r["status"] != "ok":
            errors["training_"+r["status"]] += 1
        elif meta["rep"] == 0 and null not in checked:
            probe(method, data, gid, q, r["p"])
            checks["fixed_probes"] += 1
            checked.add(null)
    return dict(**meta, **counts, **queries.score(counts))


def evaluation_row(meta, search, arcs, data, marginal, checks, errors):
    require(search["alpha"] == ALPHA, "changed evaluation threshold")
    result = replay.score(meta, search, arcs, ng.data_digest(data), marginal, {})
    result.pop("prefix_sha256")
    checks["searches"] += 1
    if search["status"] != "ok":
        errors["evaluation_"+search["status"]] += 1
    checked = set()
    for a, b, z, p in search["trace"]:
        checks["search_calls"] += 1
        checks["marginal_calls"] += int(not z and p is not None)
        if p is not None and meta["rep"] == 0 and len(z) not in checked:
            probe(meta["method"], data, study.stream(meta["graph_id"]), (a, b, tuple(z), ()), p)
            checks["conditional_probes" if z else "marginal_probes"] += 1
            checked.add(len(z))
    return result


def select(methods, training, f1, a, b):
    """Keep the evaluation reference within the same candidate set as the decision."""
    ids = [METHODS.index(m) for m in methods]
    t, y = training[ids], f1[ids]
    chosen = t.mean(axis=1).argmax()
    picks = t[:, a].mean(axis=2).argmax(axis=0)
    means, draws = y.mean(axis=1), y[:, b].mean(axis=2)
    selected = draws[picks, np.arange(len(picks))]
    gap, frequency = means.max()-means[chosen], np.mean(picks == chosen)
    within = gap <= .01+8*np.finfo(float).eps
    outcome = dict(chosen=methods[chosen], pick_probability=frequency, best_observed=methods[means.argmax()],
                   best_mean=means.max(), **queries.interval("selected_f1", means[chosen], selected),
                   **queries.interval("shortfall", gap, draws.max(axis=0)-selected),
                   within_margin=bool(within), stable=bool(frequency >= .80))
    rivals = [dict(method=m, pick_probability=np.mean(picks == j),
                   **queries.interval("adj_f1", means[j], draws[j]),
                   **queries.interval("difference", means[chosen]-means[j], selected-draws[j]))
              for j, m in enumerate(methods)]
    return outcome, rivals


def analyze(training, evaluation):
    tasks = study.schedule()

    def group(split, rows, stream):
        ids = [i for i, task in enumerate(tasks) if task["split"] == split]
        n = PLAN[split+"_per_density"]
        require([tasks[g]["density"] for g in ids] == [d for d in PLAN["density"] for _ in range(n)],
                "incorrect graph order")
        index = {(r["graph_id"], r["method"]): r for r in rows}
        require(len(index) == len(rows) and set(index) == {(i, m) for i in ids for m in METHODS}
                and all(all(r[k] == v for k, v in tasks[r["graph_id"]].items()) for r in rows),
                "unmatched graph or method")
        draws = queries.bootstrap.resamples(n, stream)
        require(draws.shape == (4000, len(ids)), "different resample design")
        return {m: [index[i, m] for i in ids] for m in METHODS}, draws

    train, a = group("training", training, 1)
    held, b = group("evaluation", evaluation, 2)
    metrics = {k: np.array([[r[k] for r in train[m]] for m in METHODS], float) for k in scores.METRICS}
    f1 = np.array([[r["adj_f1"] for r in held[m]] for m in METHODS], float)
    selection, candidates, contrasts = [], [], []
    for methods in (METHODS, SUBSET):
        decision, rivals = select(methods, metrics["balanced"], f1, a, b)
        if methods == METHODS:
            require((decision, rivals) == scores.choose(metrics["balanced"], f1, a, b),
                    "disagreement with earlier selection rule")
        selection.append(dict(settings=len(methods), **decision))
        for rival in rivals:
            method = rival["method"]
            row = dict(settings=len(methods), **rival)
            for k, matrix in metrics.items():
                row.update(scores.interval("training_"+k, matrix[METHODS.index(method)], a))
            for k in scores.COUNTS:
                row["training_"+k] = sum(r[k] for r in train[method])
            candidates.append(row)
    for left, right in settings.PAIRS:
        j, k = METHODS.index(left), METHODS.index(right)
        row = dict(left=left, right=right, **scores.interval("adj_f1", f1[j]-f1[k], b))
        for name, matrix in metrics.items():
            row.update(scores.interval("training_"+name, matrix[j]-matrix[k], a))
        contrasts.append(row)
    search = []
    for m, rows in held.items():
        search.append(dict(method=m, **frequency_scores.resources(rows),
                           true_edges=sum(r["true_edges"] for r in rows), warnings=sum(r["warning_count"] for r in rows),
                           total_wall_s=sum(r["wall_s"] for r in rows)))
    return dict(selection=selection, candidates=candidates, contrasts=contrasts, search=search)


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output directory")
    tasks = study.schedule()
    training, evaluation = [], []
    resources, checks, errors = defaultdict(list), Counter(), Counter()
    source, design, script = study.source(), digest(study.DESIGN), digest(Path(study.__file__))

    def structure(arcs):
        return frozenset((a, b) for a, b, _ in arcs)

    def transfer(read, emit, *, packing=False, results=None):
        old = {structure(ng.layers.population(ng.PLAN, i, task)[0]) for i, task in enumerate(tasks)}
        structures, hashes = set(), set()
        for i, task in enumerate(tasks):
            name = f"monotone-graph/{i:04d}.json.gz"
            payload = read(name)
            record = archive.graph_payload(payload, i)
            entries = record.pop("settings")
            arcs, data = regenerate(task)
            fingerprint, edges = ng.data_digest(data), structure(arcs)
            require(edges not in old and edges not in structures and fingerprint not in hashes,
                    "repeated graph or observations")
            structures.add(edges)
            hashes.add(fingerprint)
            require(archive.version(record.pop("python")) and record == dict(
                shard=i, **task, arcs=arcs, source=source, script=script, design=design,
                data_sha256=fingerprint, versions=ng.PINS, fold_seed=prior.cv.fold_seed(study.stream(i))),
                "wrong graph, sample or source")
            training_graph = task["split"] == "training"
            bank = study.questions(task, arcs) if training_graph else None
            marginal = {}
            for method, entry in zip(study.order(i), entries, strict=True):
                require(entry["method"] == method and set(entry) == {"method", "calls" if training_graph else "search"},
                        "wrong setting or split")
                meta = dict(**task, method=method)
                if training_graph:
                    row = training_row(meta, entry["calls"], bank, arcs, data, checks, errors)
                    training.append(dict(**row, data_sha256=fingerprint))
                    resources[method].extend(entry["calls"])
                else:
                    evaluation.append(evaluation_row(meta, entry["search"], arcs, data, marginal, checks, errors))
            emit(name, payload)
        checks.update(distinct_dags=len(structures), distinct_samples=len(hashes), original_dags=len(old))

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(tasks), "unexpected raw inputs")
        archive.pack_archive({"monotone-graph": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong monotone archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    tables = analyze(training, evaluation)
    tables.update(training=training, trials=evaluation)
    tables.update(training=training, trials=evaluation)
    costs = []
    for m in METHODS:
        cost = earlier.cost(m, None, resources[m])
        del cost["omega"]
        costs.append(cost)
    tables["costs"] = costs
    output.mkdir(parents=True)
    for name, entries in tables.items():
        tables_io.write(output/f"{name}.csv", entries)
    dependencies = (archive, original, earlier, scores, queries, queries.bootstrap, replay,
                    replay.original, replay.original.independent, earlier.fixed, replay.size, earlier.fixed.independent,
                    replay.previous, frequency_scores, tables_io, replay_selection)
    report = dict(archive_sha256=digest(pack), source=source, script=script, design=design,
                  analysis=digest(Path(__file__)), seed=PLAN["seed"], bootstrap=PLAN["paired_resamples"],
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in dependencies},
                  checks=checks, failures=errors, tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(replay_selection.compare(verify_dir, output) == len(tables)+1, "wrong monotone tables")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
