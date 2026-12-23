"""Replay discovery decisions, verify inputs and independently reconstruct graph scores."""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from math import isfinite

import numpy as np

from ci_benchmark.fci_graph import _DAGS
from ci_benchmark.runner import data_digest
from extension.discovery import (MANIFEST, PLAN, TARGET, bank, draw, graph_seed, schedule,
                                 search, source_id)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(query):
    return query[0], query[1], tuple(query[2])


@lru_cache(maxsize=64)
def check_labels(name, seed, fci):
    import networkx as nx

    from extension.discovery import design

    graph, labels, _ = design(name, seed, fci)
    dag = nx.DiGraph()
    dag.add_edges_from([(a, b) for a, b, _ in _DAGS[name][1]] if fci else graph.edges)
    separate = getattr(nx, "is_d_separator", None) or nx.d_separated
    for (i, j, z), truth in labels.items():
        require(truth == separate(dag, {i}, {j}, set(z)), f"wrong label {name} {(i, j, z)}")
    return len(labels)


def confusion(truth, estimated, prefix):
    tp = len(truth & estimated)
    return {prefix + "_tp": tp, prefix + "_fp": len(estimated) - tp,
            prefix + "_fn": len(truth) - tp,
            prefix + "_precision": tp / len(estimated) if estimated else None,
            prefix + "_recall": tp / len(truth) if truth else None,
            prefix + "_f1": 2 * tp / (len(truth) + len(estimated)) if truth or estimated else None}


def scores(graph, result, fci):
    actual = [tuple(e) for e in result["edges"]]
    expected = graph.pag_edges if fci else graph.edges
    truth = {tuple(sorted(edge[:2])) for edge in expected}
    found = {edge[:2] for edge in actual}
    metrics = confusion(truth, found, "adj")
    metrics["shd"] = len(truth ^ found)
    if fci:
        def marks(edges):
            return {(i, j, mark) for a, b, left, right in edges
                    for i, j, mark in [(a, b, left), (b, a, right)]}
        ref, obs = marks(expected), marks(actual)
        metrics.update(confusion(ref, obs, "endpoint"), exact_pag=int(ref == obs))
        metrics.update(confusion({q for q in ref if q[2] == "arrow"},
                                 {q for q in obs if q[2] == "arrow"}, "arrow"))
        def triples(nodes, skeleton):
            return {(i, c, j) for c, i, m in nodes for d, j, n in nodes
                    if i < j and c == d and m == n == "arrow" and (i, j) not in skeleton}
        true_v, pred_v = triples(ref, truth), triples(obs, found)
    else:
        sep = {(i, j): z for i, j, z in result["separators"]}
        true_v = {(a, b, c) for a, b in expected for c, d in expected
                  if a < c and b == d and (a, c) not in truth}
        pred_v = {(a, b, c) for (a, c), z in sep.items() for b in range(graph.p)
                  if b not in z and tuple(sorted((a, b))) in found and tuple(sorted((b, c))) in found}
    metrics.update(confusion(true_v, pred_v, "collider"))
    return metrics


def replay(data, fci, result, answers, labels, changed=None):
    trace = []

    def callback(i, j, z):
        q = i, j, z
        trace.append(q)
        return float(labels[q]) if changed == q else answers[q]

    actual = search(data, fci, callback)
    require(all(result[k] == v for k, v in json.loads(json.dumps(actual)).items()), "search replay mismatch")
    require(len(trace) == len(set(trace)), "duplicate callback")
    return trace


def inspect(row, case, n, method, rep):
    seed = graph_seed(case, rep)
    fci = bool(case.get("fci"))
    name = case.get("model", case["id"])
    graph, labels, _, data = draw(case, n, rep)
    check_labels(name, seed, fci)
    require((row["case"], row["n"], row["method"], row["rep"], row["graph_seed"]) ==
            (case["id"], n, method, rep, seed), "off-schedule row")
    require(row["data_sha256"] == data_digest(data), "dataset mismatch")
    require(all(isfinite(row[k]) and row[k] >= 0 for k in ("wall_s", "cpu_s", "peak_mib")), "cost")
    answers = {key(q): q[-1] for q in row["answers"]}
    require(len(answers) == len(row["answers"]) and all(q in labels and 0 <= p <= 1
            for q, p in answers.items()), "invalid answers")
    trace = [key(q) for q in row["trace"]]
    fixed = bank(labels, seed)
    info = dict(case=case["id"], n=n, method=method, rep=rep, seed=seed, wall_s=row["wall_s"],
                cpu_s=row["cpu_s"], peak_mib=row["peak_mib"], unique=len(trace))
    errors = {}
    for k in ("live", "fixed", "target", "first", "target_replay"):
        if k in row and row[k]["status"] != "ok":
            require(row[k]["status"] == "error" and bool(row[k]["error"]), "undocumented error")
            errors[k] = row[k]["error"].split(":")[0]
    info.update(errors=errors, live_ok="live" not in errors, fixed_ok="fixed" not in errors)
    require(("target" in row) == (case["id"] == "mixed_sinks"), "target schedule")
    if "target" in row and "target" not in errors:
        require(not labels[TARGET] and row["target"]["p"] == answers[TARGET], "target mismatch")
        info["target_detected"] = int(answers[TARGET] <= PLAN["alpha"])
    if info["fixed_ok"]:
        require(row["fixed"]["p"] == [answers[q] for q in fixed], "fixed mismatch")
    if info["live_ok"]:
        require(trace == replay(data, fci, row["live"], answers, labels), "trace mismatch")
        info.update(scores(graph, row["live"], fci), requests=row["live"]["requests"])
        wrong = [q for q in trace if labels[q] != (answers[q] > PLAN["alpha"])]
        info["wrong"] = len(wrong)
        if "target" in row:
            info.update(target_reached=int(TARGET in trace), deleted_12=int((1, 2) not in
                        {tuple(e) for e in row["live"]["edges"]}))
            info["original_separator"] = separator_12(row["live"])
            if row.get("target_replay", {}).get("status") == "ok":
                info["replay_separator"] = separator_12(row["target_replay"])
        for k, q in [("first", next(iter(wrong), None)),
                     ("target_replay", TARGET if "target" in row and TARGET in wrong else None)]:
            require((k in row) == (q is not None), "repair schedule")
            if q is None:
                continue
            require(key(row[k]["changed"]) == q, "wrong decision replaced")
            if k == "first":
                info.update(first_kind="false_rejection" if labels[q] else "miss",
                            first_order=len(q[2]))
            if k not in errors:
                replay(data, fci, row[k], answers, labels, q)
                after = scores(graph, row[k], fci)
                info[k + "_shd_gain"] = info["shd"] - after["shd"]
                info[k + "_collider_gain"] = after["collider_tp"] - info["collider_tp"]
                if fci:
                    info[k + "_endpoint_gain"] = after["endpoint_tp"] - info["endpoint_tp"]
    rates = {}
    for mode, queries in (("fixed", fixed), ("live", trace)):
        if mode in errors:
            continue
        for q in queries:
            stratum = mode, len(q[2]), labels[q]
            counts = rates.setdefault(stratum, [0, 0])
            counts[0] += 1
            counts[1] += int(answers[q] <= PLAN["alpha"])
    info["rates"] = rates
    if info["fixed_ok"]:
        for truth, field in [(True, "type_i"), (False, "power")]:
            info[field] = float(np.mean([r / m for (mode, _, t), (m, r) in rates.items()
                                         if mode == "fixed" and t == truth]))
        info["balanced"] = (1 - info["type_i"] + info["power"]) / 2
    return info


def separator_12(search_result):
    for i, j, z in search_result["separators"]:
        if (i, j) == (1, 2):
            return " ".join(map(str, z)) if z else "empty"
    return "retained"


def verified_rows(directory, receipt):
    import networkx as nx

    tasks = schedule()
    source = source_id()
    manifest = sha256(MANIFEST.read_bytes()).hexdigest()
    inputs, raw, environments, labels = {}, sha256(), Counter(), {}
    names = {f"{i:04d}.jsonl" for i in range(len(tasks))}
    require({p.name for p in directory.glob("*.jsonl")} == names and
            not list(directory.glob("*.partial")), "incomplete or unexpected blocks")
    for index, (case, n, method, start) in enumerate(tasks):
        payload = (directory / f"{index:04d}.jsonl").read_bytes()
        raw.update(sha256(payload).digest())
        header, *records = map(json.loads, payload.splitlines())
        require((header["index"], header["source"], header["manifest"]) ==
                (index, source, manifest), "unmatched source or schedule")
        environments["/".join(header[k] for k in ("python", "numpy", "machine"))] += 1
        require(len(records) == PLAN["block"], "incomplete block")
        for rep, row in enumerate(records, start):
            info = inspect(row, case, n, method, rep)
            identifier = case["id"], n, rep
            require(inputs.setdefault(identifier, row["data_sha256"]) == row["data_sha256"], "pairing")
            g = case.get("model", case["id"]), info["seed"], bool(case.get("fci"))
            labels[g] = check_labels(*g)
            yield info
    require(len(set(inputs.values())) == len(inputs), "dataset reuse")
    require(len(environments) == 1, "inconsistent runtime")
    receipt.update(blocks=len(tasks), datasets=len(inputs), source_sha256=source,
                   manifest_sha256=manifest, ordered_block_digests_sha256=raw.hexdigest(),
                   runtime_blocks=dict(environments), graph_instances=len(labels),
                   independently_checked_labels=sum(labels.values()), networkx=nx.__version__)
