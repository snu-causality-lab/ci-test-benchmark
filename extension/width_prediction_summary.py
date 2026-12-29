"""Replay the two KCI configurations and check the frozen direction on new graphs."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

import numpy as np

from extension import cv_graph_summary as replay, monotone_screen, paired_archive as archive
from extension import graph_queries_summary as queries, kci_dimension_summary as tables_io, replay_selection
from extension import check_kci_dimension as backend, width_prediction as study
from extension.monotone_screen import BASELINE, screen
from extension.summarize_networks import digest, require
from extension.width_prediction import ALPHA, METHODS, OMEGA, PLAN, ng


def regenerate(task):
    """Propagate effects before relabeling, separately from the trial's labeled calculation."""
    g, p = task["graph_id"], task["nodes"]
    arcs, _, _ = ng.layers.population(PLAN, g, task)
    graph, noise, _ = np.random.SeedSequence([PLAN["seed"], g]).spawn(3)
    rank = np.argsort(np.random.default_rng(graph).permutation(p))
    x = np.random.default_rng(noise).standard_normal((PLAN["n"], p))
    for i, j, w in arcs:
        require(rank[i] < rank[j], "invalid topology")
        parent = x[:, rank[i]]
        x[:, rank[j]] += w*(np.sin(1.6*parent) + .7*(np.cos(parent) - np.exp(-.5)))
    return list(map(list, arcs)), x[:, rank]


def structure(arcs):
    return frozenset((i, j) for i, j, _ in arcs)


def prior_dags():
    old = set()
    for seed in (92820261229, 2026123008):
        plan = dict(ng.PLAN, seed=seed)
        for g, task in enumerate(ng.layers.schedule(plan)):
            old.add(structure(ng.layers.population(plan, g, task)[0]))
    require(len(old) == 144, "changed prior graphs")
    return old


def probe(method, data, q, g):
    """Assemble the hybrid from backend Gram matrices without using manual widths."""
    from causallearn.utils.KCI.KCI import KCI_CInd, KCI_UInd

    class MedianZ(KCI_CInd):
        def kernel_matrix(self, *args, **kwargs):
            first = KCI_CInd(est_width="empirical", use_gp=False).kernel_matrix(*args, **kwargs)
            second = KCI_CInd(est_width="median", use_gp=False).kernel_matrix(*args, **kwargs)
            return (*first[:2], *second[2:])

    i, j, z, p = q
    x, y = data[:, [i]], data[:, [j]]
    if not z:
        expected = KCI_UInd(est_width="empirical", approx=True).compute_pvalue(x, y)[0]
    else:
        cls = MedianZ if method == "median_z" else KCI_CInd
        test = cls(est_width="empirical", use_gp=False, approx=True)
        expected = test.compute_pvalue(x, y, data[:, z])[0]
    return backend.compare(p, expected, ALPHA, 1e-6, (g, method, i, j, z))


def resamples():
    rng = np.random.default_rng(study.BOOTSTRAP_SEED)
    return np.concatenate([rng.integers(24, size=(PLAN["paired_resamples"], 24)) + start
                           for start in (0, 24)], axis=1)


def contrasts(scores, draws):
    rows = []
    for left, right in (("median_z", "empirical"), ("median_z", BASELINE), ("empirical", BASELINE)):
        delta = scores[left]-scores[right]
        interval = queries.interval("difference", delta.mean(), delta[draws].mean(axis=1))
        primary = right == "empirical"
        rows.append(dict(left=left, right=right, primary=primary, **interval,
                         direction_supported=interval["difference_lo"] > 0 if primary else None,
                         wins=int(sum(delta > 0)), ties=int(sum(delta == 0)), losses=int(sum(delta < 0))))
    return rows


def analyze(rows):
    tasks, draws = study.schedule(), resamples()
    index = {(r["graph_id"], r["method"]): r for r in rows}
    require(len(index) == len(rows) == 144 and draws.shape == (4000, 48), "incomplete prediction")
    scores, estimates = {}, []
    for m in (*METHODS, BASELINE):
        group = [index[g, m] for g in range(48)]
        require(all(all(row[k] == v for k, v in task.items()) and row["alpha"] == ALPHA and
                    (0 <= row["adj_f1"] <= 1 if row["status"] == "ok" else row["adj_f1"] == 0.)
                    for task, row in zip(tasks, group, strict=True)), "incorrect graph, score or split")
        good = [r for r in group if r["status"] == "ok"]
        values = scores[m] = np.array([r["adj_f1"] for r in group])
        totals = {k: sum(r[k] for r in good) for k in ("true_edges", "retained", "fp",
                  "lost_at_0", "lost_at_1", "lost_at_2", "lost_at_3")}
        cost = {k: None for k in ("median_cpu_s", "median_wall_s", "total_cpu_s", "total_wall_s",
                                  "max_worker_mib", "warnings")}
        if m != BASELINE:
            cost.update(median_cpu_s=median(r["cpu_s"] for r in group),
                        median_wall_s=median(r["wall_s"] for r in group),
                        total_cpu_s=sum(r["cpu_s"] for r in group), total_wall_s=sum(r["wall_s"] for r in group),
                        max_worker_mib=max(r["rss_mib"] for r in group), warnings=sum(r["warning_count"] for r in group))
        estimates.append(dict(method=m, scheduled=len(group), completed=len(good),
                              **queries.interval("adj_f1", values.mean(), values[draws].mean(axis=1)),
                              **totals, queries=sum(r["queries"] for r in group), **cost))
    return dict(scores=estimates, contrasts=contrasts(scores, draws), trials=rows)


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    require(ALPHA == monotone_screen.ALPHA == .05 and BASELINE == "hsic_only", "changed marginal comparison")
    tasks, rows, checks, failures = study.schedule(), [], Counter(), Counter()
    source, script, design = study.source(), digest(Path(study.__file__)), digest(study.DESIGN)

    def transfer(read, emit, *, packing=False, results=None):
        old, structures, samples = prior_dags(), set(), set()
        for i, task in enumerate(tasks):
            name = f"width-prediction/{i:04d}.json.gz"
            payload = read(name)
            record = archive.graph_payload(payload, i)
            entries = record.pop("settings")
            arcs, data = regenerate(task)
            fingerprint, dag = ng.data_digest(data), structure(arcs)
            require(dag not in old and dag not in structures and fingerprint not in samples, "reused graph or sample")
            structures.add(dag)
            samples.add(fingerprint)
            require(archive.version(record.pop("python")) and record == dict(
                shard=i, **task, arcs=arcs, data_sha256=fingerprint, source=source, script=script, design=design,
                versions=ng.PINS, omega=OMEGA, seed=PLAN["seed"]), "wrong sample, design or source")
            truth = replay.original.independent.targets(task["nodes"], arcs)[0]
            marginal, successful = {}, []
            for method, entry in zip(study.order(i), entries, strict=True):
                require(set(entry) == {"method", "search"} and entry["method"] == method
                        and entry["search"]["alpha"] == ALPHA, "wrong search setting")
                search = entry["search"]
                row = replay.score(dict(task, method=method), search, arcs, fingerprint, marginal, {})
                row.pop("prefix_sha256")
                if row["status"] != "ok":
                    failures[method+"_"+row["status"]] += 1
                    row.update(retained=None, lost_at_0=None, lost_at_1=None, lost_at_2=None, lost_at_3=None)
                else:
                    successful.append((row, set(map(tuple, search["edges"]))))
                rows.append(row)
                checks["searches"] += 1
                seen = set()
                for q in search["trace"]:
                    z, p = q[2:]
                    checks["calls"] += 1
                    checks["marginal_calls"] += int(not z and p is not None)
                    if p is not None and len(z) not in seen:
                        probe(method, data, q, i)
                        checks["conditional_probes" if z else "marginal_probes"] += 1
                        seen.add(len(z))
            require(fingerprint == ng.data_digest(data), "probe changed sample")
            hsic = screen(marginal, task["nodes"])
            for row, edges in successful:
                counts = monotone_screen.counts(truth, hsic, edges)
                require(counts["adj_f1"] == row["adj_f1"] and counts["tp"] == row["retained"]
                        and counts["fp"] == row["fp"] and row["lost_at_0"] == len(truth-hsic),
                        "inconsistent marginal or conditional counts")
            base = monotone_screen.counts(truth, hsic, hsic)
            rows.append(dict(**task, method=BASELINE, alpha=ALPHA, status="ok", queries=len(marginal),
                             adj_f1=base["adj_f1"], true_edges=len(truth), retained=base["tp"], fp=base["fp"],
                             lost_at_0=len(truth-hsic), lost_at_1=0, lost_at_2=0, lost_at_3=0,
                             n=PLAN["n"], data_sha256=fingerprint))
            emit(name, payload)
        checks.update(distinct_dags=len(structures), distinct_samples=len(samples), excluded_prior_dags=len(old),
                      probe_atol=1e-6)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(tasks), "unexpected prediction inputs")
        archive.pack_archive({"width-prediction": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "unexpected prediction archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    tables = analyze(rows)
    output.mkdir(parents=True)
    for name, table in tables.items():
        tables_io.write(output/f"{name}.csv", table)
    dependencies = (replay, replay.previous, replay.original, replay.original.independent, replay.size, archive,
                    monotone_screen, queries, queries.bootstrap, backend, tables_io, replay_selection)
    report = dict(archive_sha256=digest(pack), source=source, analysis=digest(Path(__file__)), script=script,
                  design=design, seed=PLAN["seed"], bootstrap=PLAN["paired_resamples"],
                  bootstrap_seed=study.BOOTSTRAP_SEED, checks=checks, failures=failures,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in dependencies},
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(replay_selection.compare(verify_dir, output) == len(tables)+1, "wrong prediction results")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    summarize(**vars(parser.parse_args()))
