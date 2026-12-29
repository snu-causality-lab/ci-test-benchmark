"""Replace the HEALTHCARE training queries while keeping all PC-Stable scores fixed."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

import numpy as np

from extension import network_local as local
from extension import summarize_networks as stats
from extension.summarize_networks import digest, require


MANIFEST = local.ROOT / "suites/healthcare-bank.json"
PUBLISHED = local.ARCHIVE / "healthcare-bank"
COLUMNS = ("n", "method", "rep", "query", "is_null", "status", "p", "original_status",
           "original_p", "wall_s", "cpu_s", "peak_mib", "warm")


def balanced(labels, values, alpha):
    """Average class accuracies over all scheduled answers, including failures."""
    correct, totals = [0, 0], [0, 0]
    for label, p in zip(labels, values, strict=True):
        totals[label] += 1
        correct[label] += int(p is not None and (p > alpha) == label)
    require(all(totals), "both classes required")
    return (correct[0] / totals[0] + correct[1] / totals[1]) / 2


def response(status, text):
    require(status in stats.FIXED_STATUS, "invalid query status")
    if status == "ok":
        p = float(text)
        require(0 <= p <= 1, "invalid p-value")
        return p
    require(text == "", "failed query returned a p-value")
    return None


def collect(models, truth_dir, original, raw, prior):
    from extension import healthcare_bank as runner
    from extension.network_truth import _truth

    spec, plan, archive = runner.design()
    network, truth = runner.prepare(models, truth_dir, spec, plan, archive)
    name = spec["case"]
    original_design = stats.load_truth(plan, truth_dir)[name]
    keys = list(map(stats.qkey, truth["bank"]))
    bank = []
    for idx, (i, j, z, label) in enumerate(keys):
        null, effect, proof = _truth(network, (i, j, z))
        require(null == label and (null or isfinite(effect)), "inconsistent population label")
        bank.append(dict(query=idx, i=i, j=j, z="|".join(map(str, z)), order=len(z), is_null=int(null),
                         proof=proof, effect=effect, retained=int(null or effect >= spec["minimum_dependence_witness"]),
                         original=int(keys[idx] in original_design["keys"])))
    ordered = sha256()
    for index in range(archive["blocks"]):
        ordered.update(bytes.fromhex(digest(original / f"{index:04d}.jsonl")))
    require(ordered.hexdigest() == archive["ordered_shard_digests_sha256"], "changed historical shards")
    tasks = runner.schedule(plan, spec)
    require(len(list(raw.glob("*.jsonl"))) == len(tasks), "unexpected HEALTHCARE shard count")
    text = StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, task in enumerate(tasks):
        shard, n, method, start = task
        with (original / f"{shard:04d}.jsonl").open() as old, (raw / f"{index:04d}.jsonl").open() as new:
            next(old)
            expected = runner.header(spec, archive, index, task, original, truth["bank"])
            require(json.loads(next(new)) == expected, f"changed block {index}")
            for rep, before, after in zip(range(start, start + plan["block"]), old, new, strict=True):
                historical, current = json.loads(before), json.loads(after)
                require(current["rep"] == historical["rep"] == rep and
                        current["data_sha256"] == historical["data_sha256"], "unpaired draw")
                prior_scores = prior[name, n, method][rep]
                original_scores = stats.observation(historical, original_design, plan["alpha"])
                require(all(original_scores[k] == v for k, v in prior_scores.items()), "changed paired scores")
                cache = {stats.qkey(q): q for q in historical["fixed"]["queries"]}
                phase = current["fixed"]
                stats.observation(dict(live=dict(status="not_scheduled"), fixed=phase),
                                  dict(keys=keys), plan["alpha"])
                cost = phase["wall_s"], phase["cpu_s"], phase["peak_mib"], int(phase["warm"])
                for qid, q in enumerate(phase["queries"]):
                    original_q = cache.get(keys[qid], {})
                    writer.writerow((n, method, rep, qid, int(q["is_null"]), q["status"], q.get("p"),
                                     original_q.get("status"), original_q.get("p"),
                                     *(cost if qid == 0 else ("",) * 4)))
    data = BytesIO()
    with gzip.GzipFile(fileobj=data, mode="wb", mtime=0) as f:
        f.write(text.getvalue().encode("ascii"))
    return bank, data.getvalue()


def read_answers(spec, plan, prior, bank, blob):
    """Keep the same draw order and the archived F1 outcome for every selection rule."""
    records = csv.reader(StringIO(gzip.decompress(blob).decode("ascii")))
    require(tuple(next(records)) == COLUMNS, "unexpected answer columns")
    require(len(bank) == spec["oracle_queries"], "wrong number of queries")
    labels = [bool(int(q["is_null"])) for q in bank]
    retained = [i for i, q in enumerate(bank) if int(q["retained"])]
    groups, metrics = defaultdict(list), []
    alpha = plan["alpha"]
    for n in plan["n"]:
        for method in plan["panels"][spec["panel"]]:
            counts = Counter()
            times, cpus, peaks = [], [], []
            for rep, previous in enumerate(prior[spec["case"], n, method]):
                values = []
                for idx, label in enumerate(labels):
                    row = next(records)
                    require(len(row) == len(COLUMNS) and
                            row[:5] == [str(n), method, str(rep), str(idx), str(int(label))],
                            "unexpected draw, query or label")
                    p = response(row[5], row[6])
                    values.append(p)
                    counts["scheduled"] += 1
                    counts["completed"] += int(p is not None)
                    counts["null_rejections" if label else "alt_rejections"] += int(p is not None and p <= alpha)
                    require(bool(row[7]) == bool(int(bank[idx]["original"])), "wrong overlap")
                    if row[7]:
                        old = response(row[7], row[8])
                        counts["overlap"] += 1
                        if old is not None and p is not None:
                            counts["overlap_valid"] += 1
                            counts["overlap_decision_changes"] += int((p > alpha) != (old > alpha))
                            counts["overlap_p_changes"] += int(abs(p - old) > 1e-7)
                    if idx == 0:
                        require(row[12] in ("0", "1") and row[9], "missing resource record")
                        for target, field in zip((times, cpus, peaks), row[9:12], strict=True):
                            if field:
                                require(isfinite(float(field)) and float(field) >= 0, "invalid resource")
                                target.append(float(field))
                    else:
                        require(not any(row[9:]), "duplicate resource record")
                outcome = dict(local_fixed=previous["balanced"], oracle_fixed=balanced(labels, values, alpha),
                               adj_f1=previous["adj_f1"], search_success=previous["search_success"])
                if len(retained) < len(bank):
                    outcome["witnessed_fixed"] = balanced([labels[i] for i in retained],
                                                          [values[i] for i in retained], alpha)
                groups[n, method].append(outcome)
            metrics.append(dict(n=n, method=method, scheduled=counts["scheduled"], completed=counts["completed"],
                                null_rejections=counts["null_rejections"], alt_rejections=counts["alt_rejections"],
                                overlap=counts["overlap"], overlap_valid=counts["overlap_valid"],
                                overlap_p_changes=counts["overlap_p_changes"],
                                overlap_decision_changes=counts["overlap_decision_changes"],
                                median_wall_s=median(times), cpu_s=sum(cpus), cpu_observed=len(cpus),
                                max_peak_mib=max(peaks, default=None)))
    require(next(records, None) is None, "extra answer rows")
    return groups, metrics


def analyze(spec, plan, groups):
    panel = plan["panels"][spec["panel"]]
    case_id = [c["id"] for c in plan["cases"]].index(spec["case"])
    rules = ["oracle_fixed", "local_fixed"]
    if "witnessed_fixed" in groups[plan["n"][0], panel[0]][0]:
        rules.append("witnessed_fixed")
    choices, training, contrasts = [], [], []
    for train, split in enumerate(local.SPLITS):
        pools = defaultdict(list)
        for n in plan["n"]:
            def scores(field, parity):
                idx = stats.sample_indices(plan, case_id, n, parity, plan["replicates"] // 2)
                values = np.array([[r[field] for r in groups[n, m][parity::2]] for m in panel], dtype=float)
                return stats.empirical_means(values.T, idx)

            accuracy = {rule: scores(rule, train) for rule in rules}
            weights = {rule: stats.winner_weights(x) for rule, x in accuracy.items()}
            target = scores("adj_f1", 1 - train)
            success = scores("search_success", 1 - train)
            weights["typed_default"] = stats.fixed_weights([stats.TYPED_DEFAULT[spec["panel"]]], panel, target.shape)
            for rule, w in weights.items():
                choices.append(dict(split=split, n=n, rule=rule,
                                    methods="|".join(m for m, v in zip(panel, w[0]) if v > 0),
                                    training_score=float(w[0] @ accuracy[rule][0]) if rule in accuracy else None,
                                    adj_f1=float(w[0] @ target[0]), search_success=float(w[0] @ success[0])))
                if rule in accuracy:
                    for j, method in enumerate(panel):
                        training.append(dict(split=split, n=n, rule=rule, method=method,
                                             balanced=float(accuracy[rule][0, j]), weight=float(w[0, j]),
                                             bootstrap_weight=float(w[1:, j].mean()), adj_f1=float(target[0, j])))
            for left in rules:
                for right in ("typed_default", "local_fixed"):
                    if left == right:
                        continue
                    name = f"{left}_minus_{right}"
                    diff = weights[left] - weights[right]
                    pair = target @ diff[0], np.sum(target * diff, axis=1)
                    contrasts.append(dict(split=split, n=n, contrast=name, **local.summarize([pair])))
                    pools[name].append(pair)
        for name, pairs in pools.items():
            contrasts.append(dict(split=split, n="all", contrast=name, **local.summarize(pairs)))
    return dict(choices=choices, training=training, contrasts=contrasts)


def check_baseline(spec, choices):
    path = local.ARCHIVE / "local/choices.csv"
    require(digest(path) == spec["local_choices_sha256"], "original choices changed")
    keys = {(r["split"], r["n"], r["rule"]): r for r in choices if r["rule"] in ("local_fixed", "typed_default")}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["case"] != spec["case"] or row["rule"] not in ("local_fixed", "typed_default"):
                continue
            match = keys.pop((row["split"], int(row["n"]), row["rule"]))
            require(match["methods"] == row["methods"], "original winner changed")
            for key in ("adj_f1", "search_success", "training_score"):
                if match[key] is not None:
                    require(isclose(match[key], float(row[key]), abs_tol=1e-12, rel_tol=0),
                            f"changed original {key}")
    require(not keys, "missing archived choices")


def run(scores, destination, *, replay=None, inputs=None):
    require(not destination.exists(), "use a fresh destination")
    spec = json.loads(MANIFEST.read_bytes())
    plan = json.loads(local.PLAN.read_bytes())
    require(digest(local.PLAN) == spec["archive_plan_sha256"] and
            digest(scores) == spec["paired_scores_sha256"], "changed paired data")
    prior = local.unpack(plan, scores.read_bytes())
    if replay is None:
        bank, blob = collect(*inputs, prior)
    else:
        pin = json.loads((PUBLISHED / "summary.json").read_bytes())
        require(digest(replay) == pin["answers_sha256"] and
                digest(PUBLISHED / "bank.csv") == pin["tables"]["bank.csv"], "changed trial data")
        with (PUBLISHED / "bank.csv").open(newline="") as f:
            bank = list(csv.DictReader(f))
        blob = replay.read_bytes()
    groups, costs = read_answers(spec, plan, prior, bank, blob)
    tables = analyze(spec, plan, groups)
    check_baseline(spec, tables["choices"])
    tables.update(bank=bank, resources=costs)
    destination.mkdir(parents=True)
    hashes = {}
    for name, rows in tables.items():
        path = destination / f"{name}.csv"
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        hashes[path.name] = digest(path)
    if replay is None:
        (destination / "answers.csv.gz").write_bytes(blob)
    summary = dict(manifest_sha256=digest(MANIFEST), summary_sha256=digest(Path(__file__)),
                   runner_sha256=digest(Path(__file__).with_name("healthcare_bank.py")),
                   answers_sha256=sha256(blob).hexdigest(), tables=hashes, new_searches=0,
                   oracle_queries=len(bank), retained=sum(int(q["retained"]) for q in bank),
                   nulls=sum(int(q["is_null"]) for q in bank),
                   **{k: sum(r[k] for r in costs) for k in ("scheduled", "completed", "overlap",
                                                           "overlap_valid", "overlap_decision_changes",
                                                           "overlap_p_changes")})
    if replay is not None:
        require(summary == pin, "replay hashes differ")
    text = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    (destination / "summary.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, metavar="ANSWERS")
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    if args.replay is None and len(args.paths) == 6:
        run(*args.paths[-2:], inputs=args.paths[:4])
    elif args.replay is not None and len(args.paths) == 2:
        run(*args.paths, replay=args.replay)
    else:
        parser.error("expected MODELS TRUTH ORIGINAL_RAW NEW_RAW SCORES OUT or --replay ANSWERS SCORES OUT")
