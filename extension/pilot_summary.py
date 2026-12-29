"""Verify PC-Stable pilot searches and compare two choices on the same held-out graphs."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np

from extension import frequency_summary as sine, graph_selector_scores as scores
from extension import monotone_summary as previous, pilot_search as study
from extension.monotone_summary import archive, frequency_scores, queries, replay, replay_selection, tables_io
from extension.pilot_search import ALPHA, MECHANISMS, METHODS, OMEGA, mono, ng
from extension.summarize_networks import digest, require

ROOT = ng.layers.ROOT/"results"
OVERLAP = ("status", "queries", "true_edges", "retained", "adj_f1", "collider_f1",
           "lost_at_0", "lost_at_1", "lost_at_2", "lost_at_3")


def check_overlap(row, original):
    require(all(str(row[k]) == original[k] for k in OVERLAP), "published training search changed")


def references():
    """Recreate fixed-query scores and retain only the original evaluation F1 for each setting."""
    pins, fixed, held, choices, old = {}, {}, {}, {}, {}
    graphs = mono.schedule()

    def table(path):
        name = ROOT/path
        receipt = json.loads((name.parent/"summary.json").read_bytes())
        pins[path] = digest(name)
        require(pins[path] == receipt["tables"][name.name], "changed published scores")
        with name.open(newline="") as stream:
            return list(csv.DictReader(stream))

    def add(mechanism, r):
        g, m = int(r["graph_id"]), r["method"]
        key = mechanism, g, m
        require(g in range(72) and m in METHODS and key not in held and key not in fixed
                and all(str(v) == r[k] for k, v in graphs[g].items()), "unexpected graph or split")
        if r["split"] == "training":
            require(not r.get("adj_f1"), "unexpected search score in fixed training data")
            counts = {k: int(r[k]) for k in scores.COUNTS}
            require(all(0 <= counts[k+"_rejected"] <= counts[k+"_completed"] <= counts[k] and counts[k] > 0
                        for k in ("null", "edge")), "invalid fixed-question counts")
            ba = queries.score(counts)["balanced"]
            require(float(r.get("balanced", ba)) == ba, "changed fixed score")
            fixed[key] = ba, r.get("data_sha256")
        else:
            value = float(r["adj_f1"])
            require(0 <= value <= 1 and r.get("status", "ok") == "ok" and float(r.get("alpha", ALPHA)) == ALPHA,
                    "invalid evaluation score")
            held[key] = value

    for r in table("frequency/selector/graphs.csv"):
        add("sine_"+r["omega"], r)
    for filename in ("training", "trials"):
        for r in table(f"frequency/monotone/{filename}.csv"):
            add("tanh", r)
    for r in table("frequency/selector/selection.csv"):
        choices["sine_"+r["omega"]] = r
    choices["tanh"], = (r for r in table("frequency/monotone/selection.csv") if r["settings"] == "10")
    require(len(fixed) == 720 and len(held) == 1440 and set(choices) == set(MECHANISMS)
            and all(m in MECHANISMS for m, _, _ in (*fixed, *held)), "incomplete reference panels")

    # The old common-HSIC RCoT adapter used 100 conditioning features at omega = 1.6.
    for path in ("frequency/trials.csv", "common-hsic/trials.csv"):
        for r in table(path):
            if r["split"] != "training" or r["model"] != "curved" or float(r["alpha"]) != ALPHA:
                continue
            if path == "common-hsic/trials.csv":
                if r["method"] != "rcot_causal_learn":
                    continue
                key = "sine_1.6", int(r["graph_id"]), "rcot_100"
            else:
                if float(r["omega"]) not in OMEGA.values():
                    continue
                key = "sine_"+r["omega"], int(r["graph_id"]), r["method"]
            require(key in fixed and key not in old and r["status"] == "ok", "duplicate or failed overlap")
            old[key] = r
    require(len(old) == 120, "missing training overlaps")
    return fixed, held, choices, old, pins


def paired_difference(pilot, fixed, held, train_ids, test_ids):
    """Reselect both configurations using the very same training and evaluation draws."""
    scores_by_draw = held[:, test_ids].mean(axis=2)

    def select(matrix):
        chosen = matrix.mean(axis=1).argmax()
        picks = matrix[:, train_ids].mean(axis=2).argmax(axis=0)
        return held[chosen].mean(), scores_by_draw[picks, np.arange(len(picks))]

    u, x = select(pilot)
    v, y = select(fixed)
    return queries.interval("pilot_minus_fixed", u-v, x-y)


def analyze(rows, fixed, held, choices):
    index = {(r["mechanism"], r["graph_id"], r["method"]): r for r in rows}
    require(len(index) == len(rows) and index.keys() == fixed.keys() and METHODS == scores.METHODS,
            "duplicate or unmatched pilot graph")
    train, test = [], []
    for t in mono.schedule():
        (train if t["split"] == "training" else test).append(t["graph_id"])
    a, b = queries.bootstrap.resamples(12, 1), queries.bootstrap.resamples(24, 2)
    require(a.shape == (4000, 24) and b.shape == (4000, 48), "changed graph resampling")
    selection, candidates, paired = [], [], []
    for mechanism in MECHANISMS:
        groups = [[index[mechanism, g, m] for g in train] for m in METHODS]
        pilot = np.array([[r["adj_f1"] for r in group] for group in groups])
        bank = np.array([[fixed[mechanism, g, m][0] for g in train] for m in METHODS])
        f1 = np.array([[held[mechanism, g, m] for g in test] for m in METHODS])
        baseline, published = scores.choose(bank, f1, a, b)
        require(all(str(v) == choices[mechanism][k] for k, v in baseline.items()), "fixed choice did not replay")
        chosen, rivals = scores.choose(pilot, f1, a, b)
        selection.extend([dict(mechanism=mechanism, rule="pilot_f1", **chosen),
                          dict(mechanism=mechanism, rule="fixed_ba", **baseline)])
        paired.append(dict(mechanism=mechanism, **paired_difference(pilot, bank, f1, a, b)))
        for j, group in enumerate(groups):
            candidates.append(dict(mechanism=mechanism, **rivals[j],
                                   fixed_pick_probability=published[j]["pick_probability"],
                                   **scores.interval("pilot_f1", pilot[j], a),
                                   **scores.interval("fixed_ba", bank[j], a),
                                   **frequency_scores.resources(group),
                                   total_wall_s=sum(r["wall_s"] for r in group),
                                   warnings=sum(r["warning_count"] for r in group)))
    return dict(selection=selection, candidates=candidates, paired=paired, trials=rows)


def regenerate(task):
    if task["mechanism"] == "tanh":
        return previous.regenerate(task)
    arcs, data = study.population(task)
    edge_list, fingerprint = sine.regenerate(dict(task, omega=OMEGA[task["mechanism"]]))
    require(list(map(list, arcs)) == edge_list and ng.data_digest(data) == fingerprint,
            "different sine observations")
    return edge_list, data


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    tasks, rows = study.schedule(), []
    fixed, held, choices, old, pins = references()
    code, design, script = study.source(), digest(study.DESIGN), digest(Path(study.__file__))
    checks, errors = Counter(), Counter()

    def transfer(read, emit, *, packing=False, results=None):
        samples = set()
        for i, task in enumerate(tasks):
            name = f"pilot-search/{i:04d}.json.gz"
            payload = read(name)
            record = archive.graph_payload(payload, i)
            entries = record.pop("settings")
            arcs, data = regenerate(task)
            fingerprint, gid = ng.data_digest(data), study.stream(task)
            require(fingerprint not in samples and archive.version(record.pop("python")) and record == dict(
                shard=i, **task, arcs=arcs, data_sha256=fingerprint, source=code, design=design, script=script,
                versions=ng.PINS, stream=gid, fold_seed=study.prior.cv.fold_seed(gid)), "changed pilot record")
            samples.add(fingerprint)
            marginal = {}
            for method, entry in zip(study.order(task), entries, strict=True):
                key = task["mechanism"], task["graph_id"], method
                require(set(entry) == {"method", "search"} and entry["method"] == method
                        and entry["search"]["alpha"] == ALPHA and fixed[key][1] in (None, fingerprint),
                        "changed setting or data")
                search = entry["search"]
                row = replay.score(dict(task, method=method), search, arcs, fingerprint, marginal, {})
                row.pop("prefix_sha256")
                rows.append(row)
                if key in old:
                    check_overlap(row, old.pop(key))
                    checks["training_overlaps"] += 1
                if row["status"] != "ok":
                    errors[row["status"]] += 1
                checked = set()
                for a, b, z, p in search["trace"]:
                    checks["calls"] += 1
                    checks["marginal_calls"] += int(not z and p is not None)
                    if p is not None and task["rep"] == 0 and len(z) not in checked:
                        previous.probe(method, data, gid, (a, b, tuple(z), ()), p)
                        checks["conditional_probes" if z else "marginal_probes"] += 1
                        checked.add(len(z))
            require(ng.data_digest(data) == fingerprint, "probe changed data")
            emit(name, payload)
        require(not old and len(rows) == 720, "missing pilot trials")
        checks.update(searches=len(rows), distinct_samples=len(samples))

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(tasks), "unexpected raw inputs")
        archive.pack_archive({"pilot-search": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong pilot archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    tables = analyze(rows, fixed, held, choices)
    output.mkdir(parents=True)
    for name, entries in tables.items():
        tables_io.write(output/f"{name}.csv", entries)
    dependencies = (archive, previous, previous.original, previous.earlier, previous.earlier.fixed,
                    previous.earlier.fixed.independent, scores, queries, queries.bootstrap, replay,
                    replay.original, replay.original.independent, replay.size, sine, frequency_scores,
                    tables_io, replay_selection)
    report = dict(archive_sha256=digest(pack), source=code, design=design, script=script,
                  analysis=digest(Path(__file__)), checks=checks, failures=errors, bootstrap=4000, inputs=pins,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in dependencies},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(replay_selection.compare(verify_dir, output) == len(tables)+1, "wrong pilot results")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
