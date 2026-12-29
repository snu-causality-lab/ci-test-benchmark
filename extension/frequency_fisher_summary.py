"""Verify Fisher Z traces and compare three PC-Stable procedures on paired DAGs."""
import argparse
from collections import Counter
import csv
from functools import partial
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from scipy.special import erfc

from extension import frequency_fisher as study, frequency_summary as previous
from extension.frequency_fisher import METHOD, PLAN, base, ng
from extension.frequency_summary import archive, original, scores, write
from extension.replay_selection import compare
from extension.summarize_networks import digest, require


def reference_trials(path):
    """Replay the original archive and retain the common HSIC answers for comparison."""
    require(digest(path) == PLAN["reference_archive_sha256"], "wrong frequency reference")
    tasks = base.schedule()
    marginal = {}

    def read_original(read, emit, **kwargs):
        def inspect(name, data):
            i = int(Path(name).name.split(".")[0])
            task = tasks[i]
            if task["method"] == PLAN["schedule_from"]:
                record = archive.graph_payload(data, i)
                for r in record["searches"]:
                    key = task["graph_id"], task["omega"], r["alpha"]
                    require(r["status"] == "ok" and key not in marginal, "missing or duplicate baseline")
                    marginal[key] = record["data_sha256"], r["trace"][:190]

        # This replay also checks HSIC across the two original methods and all thresholds.
        rows, _ = previous.transfer(read, inspect)
        return rows

    trials = archive.verify_archive(path, read_original)
    require(len(marginal) == 1296, "incomplete reference")
    return trials, marginal


def previous_fisher():
    path = previous.PRIOR / "trials.csv"
    receipt = json.loads((previous.PRIOR / "summary.json").read_bytes())
    require(digest(path) == receipt["tables"][path.name] and receipt["source"] == study.hsic.source(),
            "wrong original HSIC study")
    with path.open(newline="") as f:
        rows = {(int(r["graph_id"]), float(r["alpha"])): r for r in csv.DictReader(f)
                if r["model"] == "curved" and r["method"] == METHOD}
    require(len(rows) == 216, "missing overlapping Fisher Z trials")
    return rows


def check_answers(search, reference, corr, n):
    """Compare HSIC with the archived screen and Fisher Z with precision matrices."""
    alpha = search["alpha"]
    answered = [q for q in search["trace"] if q[-1] is not None]
    marginal = [q for q in answered if not q[2]]
    require(len(marginal) == len(reference) or search["status"] != "ok", "missing HSIC answer")
    for q, ref in zip(marginal, reference[:len(marginal)], strict=True):
        require(q[:3] == ref[:3] and abs(q[-1] - ref[-1]) <= 1e-12
                and (q[-1] > alpha) == (ref[-1] > alpha), "different HSIC decision or p-value")
    count = 0
    for order in range(1, ng.PLAN["depth"] + 1):
        queries = [q for q in answered if len(q[2]) == order]
        if not queries:
            continue
        columns = np.array([[x, y, *z] for x, y, z, _ in queries])
        precision = np.linalg.inv(corr[columns[:, :, None], columns[:, None, :]])
        rho = -precision[:, 0, 1] / np.sqrt(precision[:, 0, 0] * precision[:, 1, 1])
        p = erfc(np.sqrt((n - order - 3) / 2) * np.arctanh(abs(rho)))
        actual = np.array([q[-1] for q in queries])
        require(np.all(abs(p - actual) <= 1e-10) and np.array_equal(p > alpha, actual > alpha),
                "Fisher Z p-value or decision mismatch")
        count += len(queries)
    require(len(marginal) + count == len(answered), "untested answer")
    return Counter(marginal=len(marginal), conditional=count)


def transfer(read, emit, *, marginal, packing=False, results=None):
    source, manifest = study.source(), digest(study.MANIFEST)
    earlier = previous_fisher()
    checks, rows = Counter(), []
    for i, task in enumerate(study.schedule()):
        name = f"fisher/{i:04d}.json.gz"
        payload = read(name)
        record = archive.graph_payload(payload, i)
        searches = record.pop("searches")
        require(archive.version(record.pop("python")), "wrong interpreter")
        arcs, data = base.population(task)
        fingerprint = ng.data_digest(data)
        expected = dict(shard=i, **task, arcs=list(map(list, arcs)), data_sha256=fingerprint,
                        source=source, manifest=manifest, versions=ng.PINS)
        require(record == expected and [r["alpha"] for r in searches] == task["thresholds"], "wrong task")
        truth = original.independent.targets(task["nodes"], arcs)
        corr = np.corrcoef(data, rowvar=False)
        shared = {}
        meta = {k: v for k, v in task.items() if k != "thresholds"}
        for r in searches:
            previous.validate_search(r)
            row = original.trial(meta, r, truth, shared)
            checksum, zero = marginal.pop((task["graph_id"], task["omega"], r["alpha"]))
            require(checksum == fingerprint, "different sample")
            checks.update(check_answers(r, zero, corr, len(data)))
            if task["omega"] == 1.6 and r["alpha"] in ng.PLAN["alphas"]:
                prior = earlier.pop((task["graph_id"], r["alpha"]))
                require(all(str(row[k]) == v for k, v in prior.items()
                            if k not in ("cpu_s", "wall_s", "rss_mib", "warning_count")),
                        "Fisher Z search changed")
                checks["earlier_trials"] += 1
            row["fp"] = len(r["edges"]) - row["retained"] if r["status"] == "ok" else None
            rows.append(row)
        emit(name, payload)
    require(not marginal and not earlier and len(rows) == 1296, "incomplete Fisher Z panel")
    return rows, checks


def analyze(previous_rows, rows):
    """Subtract Fisher Z, using the same training and evaluation draw indices for all tests."""
    tasks = list(ng.layers.schedule(ng.PLAN))
    index = scores.index_trials(previous_rows, tasks)
    expected = {(w, METHOD, a, g) for w, m, a, g in index if m == PLAN["schedule_from"]}
    for r in rows:
        w, m, a, g = key = r["omega"], r["method"], r["alpha"], r["graph_id"]
        require(key in expected and all(r[k] == tasks[g][k] for k in ("split", "density")),
                "unpaired or duplicate Fisher Z trial")
        expected.remove(key)
        index[key] = r
    require(not expected, "missing Fisher Z trial")
    splits = {}
    for stream, split in enumerate(("training", "evaluation"), 1):
        ids = [g for g, task in enumerate(tasks) if task["split"] == split]
        splits[split] = ids, scores.base.resamples(ng.PLAN[split + "_per_density"], stream)
    tables = dict(fixed=[], selection=[], frequencies=[], contrasts=[])
    for w in scores.OMEGAS:
        fisher = scores.score(index, w, METHOD, splits, tables)
        for m in scores.METHODS:
            other = scores.score(index, w, m, splits, tables)
            for key, (a, held, repeat) in other.items():
                af, fheld, frepeat = fisher[key]
                for j, metric in enumerate(scores.METRICS):
                    deltas = scores.intervals(held[:, j] - fheld[:, j], repeat[:, j] - frepeat[:, j])
                    tables["contrasts"].append(dict(omega=w, method=m, rule=key[0], alpha=a, alpha_fisher=af,
                                                    metric=metric, score=held[0, j], fisher=fheld[0, j], **deltas))
    return tables


def main(raw, output, reference, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "choose a new output directory")
    prior, marginal = reference_trials(reference)
    replay = partial(transfer, marginal=marginal)
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(study.schedule()), "wrong raw directory")
        rows, checks = archive.pack_archive({"fisher": raw}, pack, replay)
    else:
        if verify_dir is not None:
            receipt = json.loads((verify_dir / "summary.json").read_bytes())
            require(digest(raw) == receipt["archive_sha256"], "wrong Fisher Z archive")
        rows, checks = archive.verify_archive(raw, replay)
        pack = raw
    tables = dict(trials=rows, **analyze(prior, rows))
    output.mkdir(parents=True)
    for k, table in tables.items():
        write(output / f"{k}.csv", table)
    deps = (previous, original, original.independent, scores, scores.base, archive)
    analysis = sha256((digest(Path(__file__)) + "".join(digest(Path(m.__file__)) for m in deps)).encode())
    report = dict(archive_sha256=digest(pack), reference_sha256=digest(reference), source=study.source(),
                  manifest=digest(study.MANIFEST), analysis=analysis.hexdigest(), checks=checks, datasets=216,
                  searches=len(rows), calls=sum(r["queries"] for r in rows), status=Counter(r["status"] for r in rows),
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 6, "incomplete Fisher Z replay")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    main(**vars(parser.parse_args()))
