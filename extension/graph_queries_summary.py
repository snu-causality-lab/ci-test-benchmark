"""Match fixed questions to archived searches and evaluate a retrospective test choice."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from extension import check_nonlinear_graphs as check, frequency_summary as prior, graph_queries as study
from extension import nonlinear_graphs_summary as bootstrap, paired_archive as archive
from extension.graph_queries import PLAN, base, ng
from extension.kci_dimension_summary import write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require

METHODS, ALPHA = PLAN["methods"], PLAN["alpha"]


def key(t):
    return int(t["graph_id"]), float(t["omega"]), t["method"]


def fixed_scores(name):
    directory = base.ROOT/"results/frequency"
    path = (directory/"fisher" if name == "fisher" else directory)/"trials.csv"
    require(digest(path) == PLAN[name+"_trials"], "changed F1 results")
    with path.open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if float(r["alpha"]) == ALPHA]
    values = {key(r): float(r["adj_f1"]) for r in rows if r["status"] == "ok"}
    require(len(values) == len(rows), "missing or duplicate search")
    return values


def references(frequency, fisher):
    """Check the earlier .05 traces and retain only questions in each fixed bank."""
    data, banks, matches = {}, {}, {}
    for name, path, module in (("frequency", frequency, base), ("fisher", fisher, study.fisher)):
        require(digest(path) == PLAN[name+"_archive"], "wrong graph archive")
        tasks, scores = module.schedule(), fixed_scores(name)
        if name == "frequency":
            tasks = sorted(enumerate(tasks), key=lambda item: key(item[1]))
        else:
            tasks = list(enumerate(tasks))

        def replay(read, emit, *, results=None):
            for j, task in tasks:
                payload = read(f"{name}/{j:04d}.json.gz")
                if ALPHA not in task["thresholds"]:
                    continue
                g, w, m = cell = key(task)
                if (g, w) not in data:
                    data[g, w] = prior.regenerate(task)
                arcs, sample = data[g, w]
                record = archive.graph_payload(payload, j)
                require(all(record[k] == v for k, v in task.items())
                        and record["arcs"] == arcs and record["data_sha256"] == sample, "changed graph sample")
                search, = [r for r in record["searches"] if r["alpha"] == ALPHA]
                truth = check.targets(task["nodes"], arcs)
                result = check.replay(search, task["nodes"], PLAN["depth"], ng.PLAN["queries_per_search"], truth, {})
                f1 = scores.pop(cell)
                require(search["status"] == "ok" and result["adj_f1"] == f1, "different adjacency F1")
                if g not in banks:
                    banks[g] = study.questions(task["nodes"], arcs, g)
                questions = {(a, b, z) for a, b, z, _ in banks[g]}
                reached = {(a, b, tuple(z)): p for a, b, z, p in search["trace"] if (a, b, tuple(z)) in questions}
                require(cell not in matches, "duplicate trace")
                matches[cell] = sample, f1, banks[g], reached

        archive.verify_archive(path, replay)
        require(not scores, "missing search traces")
    require(len(data) == 216 and len(set(sample for _, sample in data.values())) == 216
            and len(banks) == 72 and len(matches) == 648, "missing comparison")
    return matches


def validate(row, query, trace):
    a, b, z, null = query
    p, status = row["p"], row["status"]
    require((status == "ok" and type(p) is float and 0 <= p <= 1)
            or (status in study.ERRORS and p is None), "invalid fixed outcome")
    require(all(type(row[k]) is float and np.isfinite(row[k]) and row[k] >= 0
                for k in ("wall_s", "cpu_s", "peak_mib"))
            and type(row["warnings"]) is int and row["warnings"] >= 0, "invalid resources")
    expected = dict(a=a, b=b, z=z, null=null, status=status, p=p, wall_s=row["wall_s"], cpu_s=row["cpu_s"],
                    warnings=row["warnings"], peak_mib=row["peak_mib"])
    require(json.dumps(row) == json.dumps(expected), "unexpected fixed query or fields")
    reached = (a, b, z) in trace
    if reached and p is not None:
        previous = trace[a, b, z]
        require(abs(p-previous) <= 1e-6 and (p <= ALPHA) == (previous <= ALPHA), "different overlapping answer")
    return reached, p is not None, p is not None and p <= ALPHA


def fraction(k, n):
    return k/n if n else None


def score(c):
    """Failures contribute zero credit in either class."""
    specificity = (c["null_completed"]-c["null_rejected"])/c["null"]
    recall = c["edge_rejected"]/c["edge"]
    return dict(null_rate=fraction(c["null_rejected"], c["null_completed"]),
                edge_recall=fraction(c["edge_rejected"], c["edge_completed"]),
                balanced=(specificity+recall)/2)


def transfer(read, emit, *, matches, packing=False, results=None):
    rows, counts, errors = [], defaultdict(Counter), Counter()
    code = study.source()
    for j, task in enumerate(study.schedule()):
        name = f"graph-queries/{j:04d}.json"
        payload = read(name)
        sample, f1, bank, trace = matches.pop(key(task))
        trials = json.loads(payload)["rows"]
        expected = dict(shard=j, **task, source=code, data_sha256=sample, versions=ng.PINS, rows=trials)
        require(json.dumps(expected).encode() == payload and len(trials) == len(bank), "bad fixed record")
        c = Counter({label+suffix: 0 for label in ("null", "edge") for suffix in
                     ("", "_completed", "_rejected", "_reached", "_reached_rejected")})
        delta = 0.
        for query, trial in zip(bank, trials, strict=True):
            a, b, z, null = query
            reached, completed, rejected = validate(trial, query, trace)
            label = "null" if null else "edge"
            c[label] += 1
            c[label+"_completed"] += completed
            c[label+"_rejected"] += rejected
            c[label+"_reached"] += reached
            c[label+"_reached_rejected"] += reached and rejected
            if not completed:
                errors[trial["status"]] += 1
            elif reached:
                delta = max(delta, abs(trial["p"]-trace[a, b, z]))
            for order in (0, len(z)):
                cell = counts[task["split"], task["omega"], task["method"], label, order]
                cell.update(scheduled=1, completed=completed, rejected=rejected, reached=reached,
                            reached_completed=reached and completed, reached_rejected=reached and rejected)
        rows.append(dict(**task, **c, **score(c), adj_f1=f1, max_abs_difference=delta,
                         **{k: sum(t[k] for t in trials) for k in ("wall_s", "cpu_s", "warnings")},
                         peak_mib=max(t["peak_mib"] for t in trials)))
        emit(name, payload)
    require(not matches, "missing fixed trials")
    rates = []
    for (split, omega, method, label, order), c in sorted(counts.items()):
        k, n = c["rejected"], c["completed"]
        u, v = k-c["reached_rejected"], n-c["reached_completed"]
        total = c["scheduled"]
        rates.append(dict(split=split, omega=omega, method=method, label=label, order=order or "all", **c,
                          rate=fraction(k, n), worst_low=k/total, worst_high=(k+total-n)/total,
                          reached_rate=fraction(c["reached_rejected"], c["reached_completed"]),
                          unreached_completed=v, unreached_rejected=u, unreached_rate=fraction(u, v)))
    return sorted(rows, key=key), rates, errors


def interval(name, point, draws):
    lo, hi = bootstrap.comparison(draws)
    return {name: point, name+"_lo": lo, name+"_hi": hi}


def choose(training, f1, train_ids, test_ids):
    """Choose by graph-balanced training scores and recompute the hindsight maximum on each draw."""
    means = f1.mean(axis=1)
    chosen = training.mean(axis=1).argmax()
    picks = training[:, train_ids].mean(axis=2).argmax(axis=0)
    scores = f1[:, test_ids].mean(axis=2)
    selected = scores[picks, np.arange(len(picks))]
    gap = means.max() - means[chosen]
    result = dict(chosen=METHODS[chosen], best_observed=METHODS[means.argmax()], best_mean=means.max(),
                  **interval("selected_f1", means[chosen], selected),
                  **interval("shortfall", gap, scores.max(axis=0)-selected),
                  within_margin=gap <= PLAN["shortfall_margin"])
    contrasts = [dict(method=m, pick_probability=np.mean(picks == j),
                      **interval("adj_f1", means[j], scores[j]),
                      **interval("difference", means[chosen]-means[j], selected-scores[j]))
                 for j, m in enumerate(METHODS)]
    return result, contrasts


def analyze(rows):
    records = {key(row): row for row in rows}
    tasks = list(ng.layers.schedule(ng.PLAN))
    require(len(records) == len(rows) == 648 and all(
        all(tasks[r["graph_id"]][name] == r[name] for name in ("density", "split", "rep")) for r in rows),
        "unmatched graphs")
    splits = {}
    for stream, split in enumerate(("training", "evaluation"), 1):
        ids = [g for g, t in enumerate(tasks) if t["split"] == split]
        splits[split] = ids, bootstrap.resamples(ng.PLAN[split+"_per_density"], stream)
    choices, candidates = [], []
    for w in PLAN["omega"]:
        metrics = [dict(omega=w) for _ in METHODS]
        for split, (ids, draws) in splits.items():
            for j, method in enumerate(METHODS):
                group = [records[g, w, method] for g in ids]
                for metric in ("null_rate", "edge_recall", "balanced"):
                    vector = np.array([r[metric] for r in group], float)
                    prefix = split+"_"+metric
                    if np.isfinite(vector).all():
                        stats = interval(prefix, vector.mean(), vector[draws].mean(axis=1))
                    else:
                        stats = {prefix+s: None for s in ("", "_lo", "_hi")}
                    metrics[j].update(stats)
                metrics[j][split+"_cpu_s"] = sum(r["cpu_s"] for r in group)
        train_ids, a = splits["training"]
        eval_ids, b = splits["evaluation"]
        train = np.array([[records[g, w, m]["balanced"] for g in train_ids] for m in METHODS])
        f1 = np.array([[records[g, w, m]["adj_f1"] for g in eval_ids] for m in METHODS])
        choice, rivals = choose(train, f1, a, b)
        choices.append(dict(omega=w, **choice))
        candidates.extend(dict(**row, **rival) for row, rival in zip(metrics, rivals, strict=True))
    return dict(selection=choices, candidates=candidates)


def main(raw, output, frequency, fisher, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    if verify_dir is not None:
        pin = json.loads((verify_dir/"summary.json").read_bytes())
        require(pack is None and digest(raw) == pin["archive_sha256"], "wrong fixed archive")
    process = partial(transfer, matches=references(frequency, fisher))
    if pack is not None:
        require(len(list(raw.iterdir())) == 648, "wrong number of raw shards")
        graphs, rates, failures = archive.pack_archive({"graph-queries": raw}, pack, process)
    else:
        graphs, rates, failures = archive.verify_archive(raw, process)
        pack = raw
    tables = dict(graphs=graphs, rates=rates, **analyze(graphs))
    output.mkdir(parents=True)
    for k, table in tables.items():
        write(output/f"{k}.csv", table)
    deps = (study, bootstrap, archive, prior, check)
    analysis = sha256((digest(Path(__file__))+"".join(digest(Path(m.__file__)) for m in deps)).encode()).hexdigest()
    overall = [r for r in rates if r["order"] == "all"]
    report = dict(archive_sha256=digest(pack), source=study.source(), manifest=digest(study.MANIFEST),
                  analysis=analysis, frequency_archive=digest(frequency), fisher_archive=digest(fisher),
                  bootstrap=PLAN["bootstrap"], graphs=72, searches=len(graphs), failures=failures,
                  calls=sum(r["scheduled"] for r in overall), matched_answers=sum(r["reached_completed"] for r in overall),
                  largest_difference=max(r["max_abs_difference"] for r in graphs),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 5, "missing fixed comparison outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--frequency", type=Path, required=True)
    parser.add_argument("--fisher", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
