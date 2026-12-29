"""Match new training and edge queries to published results and repeat selection."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from extension import graph_selector as study, graph_selector_scores as scores
from extension import graph_settings_summary as earlier
from extension import graph_marginal as marginal
from extension.graph_selector import ng, prior, settings
from extension.graph_settings_summary import ROOT, archive, regenerate, write, compare
from extension.summarize_networks import digest, require

FIELDS = ("null", "null_completed", "null_rejected", "edge", "edge_completed", "edge_rejected")


def inputs():
    """Pin earlier per-graph counts, F1 and sample fingerprints before joining."""
    pins = {}

    def table(folder, name):
        path = ROOT/folder/name
        pin = json.loads((path.parent/"summary.json").read_bytes())["tables"][name]
        require(digest(path) == pin, "changed graph summary")
        pins[str(path.relative_to(ROOT))] = pin
        with path.open(newline="") as f:
            return list(csv.DictReader(f))

    fixed, nulls, f1, samples = {}, {}, {}, {}
    for r in table("queries", "graphs.csv"):
        g, w, m = int(r["graph_id"]), float(r["omega"]), r["method"]
        if m in prior.PLAN["paired_reference"] and w in study.OMEGAS:
            fixed[g, w, m] = {k: int(r[k]) for k in FIELDS}
    for r in table("nulls", "graphs.csv"):
        if r["order"] == r["subset"] == "all" and float(r["omega"]) in study.OMEGAS:
            for m in prior.PLAN["methods"]:
                nulls[int(r["graph_id"]), float(r["omega"]), m] = (
                    int(r["scheduled"]), int(r[m+"_completed"]), int(r[m+"_rejected"]))
    for r in table("settings", "counts.csv"):
        if r["subset"] == "all" and float(r["omega"]) in study.OMEGAS:
            nulls[int(r["graph_id"]), float(r["omega"]), r["method"]] = (
                int(r["scheduled"]), int(r["completed"]), int(r["rejected"]))
    for folder in ("", "balanced", "cv", "settings"):
        for r in table(folder, "trials.csv"):
            g, w, m = int(r["graph_id"]), float(r["omega"]), r["method"]
            if (int(r.get("n", 256)) == 256 and w in study.OMEGAS and float(r["alpha"]) == .05
                    and r["split"] == "evaluation"):
                require((g, w, m) not in f1 and r["status"] == "ok", "expected a unique completed search")
                f1[g, w, m] = float(r["adj_f1"])
                if folder:
                    require(samples.setdefault((g, w), r["data_sha256"]) == r["data_sha256"], "different samples")
    require((len(fixed), len(nulls), len(f1), len(samples)) == (288, 768, 960, 96), "missing published results")
    return fixed, nulls, f1, samples, pins


def validate(r, q, null, method):
    r = r.copy()
    require(r.pop("null") is null, "changed query class")
    if method in settings.CONFIGS:
        earlier.validate(q, r)
    else:
        earlier.fixed.validate(r, q, method)


def tally(c, r):
    label = "null" if r["null"] else "edge"
    ok = r["status"] == "ok"
    c[label] += 1
    c[label+"_completed"] += int(ok)
    c[label+"_rejected"] += int(ok and r["p"] <= .05)


def probe(method, data, gid, q, p):
    if method in settings.CONFIGS:
        check = earlier.direct(method, data, q, gid)
        earlier.previous.compare_p(p, check, .05, 1e-7, (gid, method, *q[:3]))
    else:
        earlier.fixed.probe(data, gid, q, method, p)


def traces(archives, samples, pins):
    """Keep only reached direct edges in the eight additional .05 searches."""
    result = {}

    def capture(g, w, ref, method, search):
        if method not in study.NEW or search["alpha"] != .05:
            return
        key = g, w, method
        require(key not in result and ref["sample"] == samples[g, w], "different search or data")
        edges = {tuple(sorted((a, b))) for a, b, _ in ref["arcs"]}
        result[key] = {(a, b, tuple(z)): p for a, b, z, p in search["trace"] if z and (a, b) in edges}

    _, report = marginal.load(archives, capture)
    pins.update(report["archives"])
    require(len(result) == 768, "incomplete search collection")
    return result


def summarize(raw, output, archives, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    fixed, nulls, f1, samples, pins = inputs()
    reached = traces(archives, samples, pins)
    rows, resources, checks, failures = [], defaultdict(list), Counter(), Counter()
    source = study.source()

    def transfer(read, emit, *, packing=False, results=None):
        for i, task in enumerate(study.schedule()):
            name = f"graph-selector/{i:04d}.json.gz"
            payload = read(name)
            record = archive.graph_payload(payload, i)
            entries = record.pop("settings")
            arcs, fingerprint = regenerate(task)
            g, w = task["graph_id"], task["omega"]
            evaluation = task["split"] == "evaluation"
            require(archive.version(record.pop("python"))
                    and record == dict(shard=i, **task, data_sha256=fingerprint, source=source, versions=ng.PINS)
                    and (not evaluation or samples[g, w] == fingerprint), "wrong graph or trial code")
            if task["rep"] == 0:
                _, data = study.base.population(task)
                require(ng.data_digest(data) == fingerprint, "probe observations differ")
            bank = list(study.questions(task, arcs))
            for method, entry in zip(study.order(task), entries, strict=True):
                require(set(entry) == {"method", "calls"} and entry["method"] == method, "wrong setting")
                key = g, w, method
                c = dict.fromkeys(FIELDS, 0)
                trace = reached.pop(key) if evaluation else {}
                if evaluation:
                    c.update(zip(FIELDS[:3], nulls.pop(key), strict=True))
                seen = set()
                for (q, null), r in zip(bank, entry["calls"], strict=True):
                    validate(r, q, null, method)
                    tally(c, r)
                    resources[method, w].append(r)
                    checks[task["split"]+"_calls"] += 1
                    if r["status"] != "ok":
                        failures[r["status"]] += 1
                        continue
                    if q[:3] in trace:
                        earlier.previous.compare_p(r["p"], trace[q[:3]], .05, 1e-9, (key, q))
                        checks["search_matches"] += 1
                    if task["rep"] == 0 and null not in seen:
                        probe(method, data, g, q, r["p"])
                        seen.add(null)
                        checks["probes"] += 1
                fixed[key] = c
            for method in scores.METHODS:
                key = g, w, method
                rows.append(dict(**task, method=method, **fixed.pop(key), adj_f1=f1.pop(key) if evaluation else None))
            emit(name, payload)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 144, "unexpected input")
        archive.pack_archive({"graph-selector": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong selector archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    require(not (fixed or nulls or reached or f1) and checks["training_calls"] == 52896
            and checks["evaluation_calls"] == 22688, "incomplete trial bank")
    tables = scores.analyze(rows)
    tables["graphs"] = rows
    tables["costs"] = [earlier.cost(m, w, v) for (m, w), v in sorted(resources.items())]
    output.mkdir(parents=True)
    for name, entries in tables.items():
        write(output/f"{name}.csv", entries)
    report = dict(archive_sha256=digest(pack), source=source, analysis=digest(Path(__file__)),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (archive, earlier, scores, marginal)},
                  checks=checks, failures=failures, inputs=pins, bootstrap=4000,
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 7, "missing results")
    print(json.dumps(checks))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("archives", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
