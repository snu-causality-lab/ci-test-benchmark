"""Reconstruct graph inputs, match HSIC and fixed queries, and score all configurations."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from math import erfc, sqrt
from pathlib import Path
import warnings

import numpy as np
from scipy.spatial.distance import cdist

from extension import cv_graph_summary as previous, graph_settings as study
from extension import graph_settings_scores as scores, graph_nulls_summary as fixed
from extension.frequency_summary import archive, regenerate, write
from extension.graph_settings import ng, base
from extension.replay_selection import compare
from extension.summarize_networks import digest, require

ROOT = base.ROOT / "results/frequency"


def references():
    source = ROOT/"nulls/graphs.csv"
    pin = json.loads((source.parent/"summary.json").read_bytes())
    require(digest(source) == pin["tables"][source.name], "unverified fixed-null counts")
    groups = []
    with source.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["order"] != "all":
                continue
            for method in fixed.METHODS:
                groups.append(dict(graph_id=int(row["graph_id"]), density=row["density"], omega=float(row["omega"]),
                                   subset={"all": "all", "common_parent": "common"}[row["subset"]],
                                   method=method, scheduled=int(row["scheduled"]),
                                   completed=int(row[method+"_completed"]), rejected=int(row[method+"_rejected"])))
    earlier = previous.published(ROOT/"cv", "trials.csv")
    require(len(groups) == 144*2*5 and len(earlier) == 192, "missing prior graph results")
    return groups, earlier


def direct(method, data, q, gid):
    from causallearn.utils.KCI.KCI import KCI_CInd
    from causallearn.utils.RCIT.RCIT import RCIT

    a, b, z, _ = q
    x, y, zmat = data[:, [a]], data[:, [b]], data[:, z]
    if method == study.MEDIAN:
        return KCI_CInd(est_width="median", approx=True, use_gp=False).compute_pvalue(x, y, zmat)[0]
    if method == study.SMALL:
        design = (zmat-zmat.mean(0))/zmat.std(0)
        dist = cdist(design, design, "sqeuclidean")
        width2 = np.median(dist[dist > 0])
        gram = np.exp(-.5*dist/width2)
        n = len(data)
        system = np.ones((n+1, n+1))
        system[-1, -1] = 0
        system[:n, :n] = gram + n*.0001*np.eye(n)
        weights = np.linalg.solve(system, np.vstack((np.hstack((x, y)), [0., 0.])))
        products = weights[:-1].prod(axis=1)
        return erfc(abs(products.mean())*sqrt(n/2)/products.std())
    port, k = method.split("_")
    rng = np.random.default_rng(study.seed_for(ng.PLAN["seed"], gid, port+"_causal_learn", a, b, tuple(z)))
    np.random.seed(int(rng.integers(0, 2**32, dtype=np.uint32)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        fit = RCIT(approx="lpd4", num_f=int(k), num_f2=5, rcit=port == "rcit")
        return fit.compute_pvalue(x, y, zmat)[0]


def validate(q, r):
    a, b, z, common = q
    require(set(r) == {"a", "b", "z", "common", "status", "p", "cpu_s", "wall_s",
                       "warnings", "categories", "peak_mib"}
            and (r["a"], r["b"], r["z"], r["common"]) == (a, b, list(z), list(common)),
            "changed fixed query")
    require(all(np.isfinite(r[k]) and r[k] >= 0 for k in ("wall_s", "cpu_s", "warnings", "peak_mib"))
            and r["peak_mib"] > 0 and r["categories"] == sorted(set(r["categories"]))
            and all(c.isidentifier() for c in r["categories"])
            and (len(r["categories"]) <= r["warnings"]) and bool(r["warnings"]) == bool(r["categories"]),
            "invalid timing or warning field")
    p = r["p"]
    require((r["status"] == "ok" and type(p) is float and 0 <= p <= 1)
            or (r["status"] in archive.ERRORS and p is None), "invalid fixed outcome")


def cost(method, w, rows):
    result = dict(omega=w, method=method, scheduled=len(rows),
                  failed=sum(r["status"] != "ok" for r in rows),
                  warned=sum(bool(r["warnings"]) for r in rows), warnings=sum(r["warnings"] for r in rows),
                  max_worker_mib=max(r["peak_mib"] for r in rows))
    for key in ("cpu_s", "wall_s"):
        result["total_"+key] = sum(r[key] for r in rows)
        result["median_"+key] = np.median([r[key] for r in rows])
    return result


def tally(task, method, calls):
    for subset in ["all", "common"]:
        rows = [r for r in calls if subset == "all" or r["common"]]
        valid = [r["p"] for r in rows if r["status"] == "ok"]
        yield dict(graph_id=task["graph_id"], density=task["density"], omega=task["omega"], subset=subset,
                   method=method, scheduled=len(rows), completed=len(valid), rejected=sum(p <= .05 for p in valid))


def summarize(raw, output, archives, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a fresh output")
    groups, trials = references()
    old, hashes, marginal = previous.references(archives/"frequency-v2.9.0.tar.gz",
                                               archives/"balanced-graph-v2.12.0.tar.gz")
    trials.extend(old)
    require(len(trials) == 768, "missing reference searches")
    code = study.source()
    resources, checks, failures, notices = defaultdict(list), Counter(), Counter(), Counter()

    def transfer(read, emit, *, packing=False, results=None):
        for i, task in enumerate(study.schedule()):
            name = f"graph-settings/{i:04d}.json.gz"
            content = read(name)
            record = archive.graph_payload(content, i)
            entered = record.pop("settings")
            require(archive.version(record.pop("python")), "invalid interpreter")
            gid, w = task["graph_id"], task["omega"]
            arcs, fingerprint = regenerate(task)
            require(record == dict(shard=i, **task, arcs=arcs, data_sha256=fingerprint, source=code,
                                   versions=ng.PINS), "changed data or source")
            if w != .8:
                require(hashes[gid, w] == fingerprint, "changed graph observations")
            bank = list(study.prior.nulls(task, arcs))
            if task["rep"] == 0:
                _, data = base.population(task)
                require(ng.data_digest(data) == fingerprint, "probe data changed")
            for method, result in zip(study.order(task), entered, strict=True):
                require(set(result) == {"method", "calls", "searches"} and result["method"] == method,
                        "unexpected setting")
                seen, fixed_calls, shared = set(), {}, {}
                for q, r in zip(bank, result["calls"], strict=True):
                    a, b, z, _ = q
                    validate(q, r)
                    resources[method, w].append(r)
                    notices.update(r["categories"])
                    fixed_calls[a, b, tuple(z)] = r["p"]
                    if r["status"] != "ok":
                        failures[r["status"]] += 1
                    elif task["rep"] == 0 and len(z) not in seen:
                        seen.add(len(z))
                        p = direct(method, data, q, gid)
                        previous.compare_p(r["p"], p, .05, 1e-7, (gid, method, *q[:3]))
                        checks["fixed_probes"] += 1
                require(len(bank) == len(fixed_calls), "duplicate fixed query")
                groups.extend(tally(task, method, result["calls"]))
                for alpha, search in zip(study.thresholds(task), result["searches"], strict=True):
                    require(search["alpha"] == alpha, "changed threshold")
                    row = previous.score(dict(task, method=method), search, arcs, fingerprint, marginal[gid, w], shared)
                    trials.append(row)
                    if search["status"] != "ok":
                        failures[search["status"]] += 1
                    for a, b, z, p in search["trace"]:
                        checks["search_calls"] += 1
                        if not z:
                            checks["marginal_calls"] += 1
                        elif p is not None and fixed_calls.get((a, b, tuple(z))) is not None:
                            ref = fixed_calls[a, b, tuple(z)]
                            previous.compare_p(ref, p, alpha, 1e-9, (gid, method, a, b, z))
                            checks["fixed_matches"] += 1
            emit(name, content)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 144, "unexpected input")
        archive.pack_archive({"graph-settings": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_text())["archive_sha256"],
                    "incorrect published trials")
        archive.verify_archive(raw, transfer)
        pack = raw
    tables = scores.analyze(trials, groups)
    tables["costs"] = [cost(m, w, entries) for (m, w), entries in sorted(resources.items())]
    fields = list(trials[0])
    tables["trials"] = [{k: r[k] for k in fields} for r in trials[768:]]
    tables["counts"] = groups[144*2*5:]
    require(sum(len(v) for v in resources.values()) == 92538 and len(trials) == 1920, "incomplete panel")
    output.mkdir(parents=True)
    for name, rows in tables.items():
        write(output/f"{name}.csv", rows)
    report = dict(archive_sha256=digest(pack), source=code, analysis=digest(Path(__file__)),
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (archive, previous, fixed, scores)},
                  inputs={name: digest(ROOT/name) for name in ["nulls/graphs.csv", "cv/trials.csv"]},
                  fixed_calls=92538, searches=1152, failures=failures, checks=checks,
                  fixed_warning_calls=notices, bootstrap=4000,
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 8, "missing graph results")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("archives", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
