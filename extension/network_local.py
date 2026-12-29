"""Select a CI test on labeled draws from the target or its two peer networks."""

import argparse
from collections import defaultdict
import csv
import gzip
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import isclose
from pathlib import Path

import numpy as np

from extension import summarize_networks as stats
from extension.summarize_networks import digest, require


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "results/networks"
PLAN = ROOT / "suites/networks.json"
SPLITS = ("even_to_odd", "odd_to_even")
CONTRASTS = (("local_fixed", "fixed"), ("local_fixed", "typed_default"),
             ("local_fixed", "pilot"), ("fixed", "typed_default"), ("pilot", "typed_default"))
FIELDS = ("case", "n", "method", "rep", "null_scheduled", "null_valid", "null_correct",
          "alt_scheduled", "alt_valid", "alt_correct", "balanced", "adj_f1", "search_success")


def grid(plan):
    for case in plan["cases"]:
        for n in plan["n"]:
            for method in plan["panels"][case["panel"]]:
                yield case["id"], n, method


def pack(plan, groups):
    """Export only paired scalar outcomes and scheduled, valid and correct counts."""
    text = StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(FIELDS)
    for key in grid(plan):
        for row in groups[key]:
            nulls, valid, fp, alts, answered, tp = row["counts"]
            writer.writerow((*key, row["rep"], nulls, valid, valid - fp, alts, answered, tp,
                             row["balanced"], row["adj_f1"], int(row["search_success"])))
    out = BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0) as stream:
        stream.write(text.getvalue().encode("ascii"))
    return out.getvalue()


def unpack(plan, blob):
    rows = csv.reader(StringIO(gzip.decompress(blob).decode("ascii")))
    require(tuple(next(rows)) == FIELDS, "unexpected draw columns")
    groups = defaultdict(list)
    scheduled = ((key, rep) for key in grid(plan) for rep in range(plan["replicates"]))
    for (key, rep), row in zip(scheduled, rows, strict=True):
        require(len(row) == len(FIELDS) and (row[0], int(row[1]), row[2]) == key and int(row[3]) == rep,
                "draw schedule mismatch")
        nulls, valid, tn, alts, answered, tp = map(int, row[4:10])
        require(0 <= tn <= valid <= nulls and 0 <= tp <= answered <= alts and min(nulls, alts) > 0,
                "invalid fixed-query counts")
        balanced, f1 = map(float, row[10:12])
        success = int(row[12])
        require(balanced == (tn / nulls + tp / alts) / 2, "wrong balanced accuracy")
        require(success in (0, 1) and 0 <= f1 <= success, "invalid search score")
        groups[key].append(dict(balanced=balanced, adj_f1=f1, search_success=success))
    return groups


def split_scores(plan, groups):
    """Retain the original paired draw indices wherever a source is reused."""
    scores = {}
    for idx, case in enumerate(plan["cases"]):
        name = case["id"]
        panel = plan["panels"][case["panel"]]
        for n in plan["n"]:
            for half in (0, 1):
                indices = stats.sample_indices(plan, idx, n, half, plan["replicates"] // 2)
                sources = [groups[name, n, method][half::2] for method in panel]
                scores[name, n, half] = {
                    metric: stats.empirical_means(np.asarray([[r[metric] for r in rows]
                                                             for rows in sources], dtype=float).T, indices)
                    for metric in ("balanced", "adj_f1", "search_success")}
    return scores


def summarize(series):
    held, repeated = np.mean(series, axis=0)
    effects = np.asarray([s[0][0] for s in series])
    result = dict(cells=len(series), adj_f1=float(held[0]), higher=int(sum(effects > 1e-12)),
                  tied=int(sum(abs(effects) <= 1e-12)), lower=int(sum(effects < -1e-12)))
    stats.intervals(result, "adj_f1", held[1:])
    stats.intervals(result, "adj_f1_reselect", repeated[1:])
    return result


def analyze(plan, groups):
    scores = split_scores(plan, groups)
    choices, contrasts, overview = [], [], []
    panels = {case["id"]: case["panel"] for case in plan["cases"]}
    for train, split in enumerate(SPLITS):
        grouped = defaultdict(list)
        for name, kind in panels.items():
            panel = plan["panels"][kind]
            peers = [k for k, v in panels.items() if v == kind and k != name]
            for n in plan["n"]:
                meta = dict(split=split, case=name, n=n, panel=kind)
                target = scores[name, n, 1 - train]
                utility = target["adj_f1"]
                training = {"local_fixed": scores[name, n, train]["balanced"]}
                for rule, metric in (("fixed", "balanced"), ("pilot", "adj_f1")):
                    training[rule] = np.mean([scores[k, n, train][metric] for k in peers], axis=0)
                weights = {rule: stats.winner_weights(values) for rule, values in training.items()}
                weights["typed_default"] = stats.fixed_weights([stats.TYPED_DEFAULT[kind]], panel, utility.shape)
                for rule, w in weights.items():
                    sources = {"local_fixed": name, "typed_default": ""}.get(rule, "|".join(peers))
                    row = dict(meta, rule=rule, sources=sources,
                               methods="|".join(m for m, x in zip(panel, w[0]) if x > 0),
                               training_score=float(w[0] @ training[rule][0]) if rule in training else None)
                    for metric, values in target.items():
                        row[metric] = float(w[0] @ values[0])
                    choices.append(row)
                for left, right in CONTRASTS:
                    key = f"{left}_minus_{right}"
                    delta = weights[left] - weights[right]
                    pair = (utility @ delta[0], np.sum(utility * delta, axis=1))
                    contrasts.append(dict(meta, contrast=key, **summarize([pair])))
                    grouped[key].append((name, pair))
        # Filter only after all choices and evaluation outcomes have been fixed.
        for key, results in grouped.items():
            for scope, case in [("all", ""), *((s, k) for k in panels for s in ("only", "omit"))]:
                series = [v for k, v in results if scope == "all" or (case == k) == (scope == "only")]
                overview.append(dict(split=split, scope=scope, case=case, contrast=key, **summarize(series)))
    return dict(choices=choices, contrasts=contrasts, overview=overview)


def check_prior(tables, receipt):
    """Check both historical splits against the published choices and paired intervals."""
    def compare(filename, expected, fields):
        path = ARCHIVE / filename
        require(digest(path) == receipt["tables"][filename], f"changed {filename}")
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                key = tuple(row[k] for k in fields)
                if key not in expected:
                    continue
                for k, v in expected.pop(key).items():
                    ok = isclose(v, float(row[k]), abs_tol=1e-12, rel_tol=0) if isinstance(v, float) else str(v) == row[k]
                    require(ok, f"{filename} mismatch at {key} {k}")
        require(not expected, f"missing records in {filename}")

    expected = {(r["split"], r["case"], str(r["n"]), r["rule"]):
                {k: r[k] for k in ("methods", "balanced", "adj_f1", "search_success")}
                for r in tables["choices"] if r["rule"] != "local_fixed"}
    compare("choices.csv", expected, ("split", "case", "n", "rule"))
    expected = {(r["split"], "all", r["contrast"]):
                {k: v for k, v in r.items() if k not in ("scope", "case", "contrast", "split")}
                for r in tables["overview"] if r["scope"] == "all" and not r["contrast"].startswith("local_")}
    compare("transfer_overview.csv", expected, ("split", "pool", "contrast"))


def run(plan_path, destination, *, truth=None, raw=None, replay=None):
    require(not destination.exists(), "use a fresh destination")
    plan = json.loads(plan_path.read_bytes())
    receipt = json.loads((ARCHIVE / "summary.json").read_bytes())
    require(digest(plan_path) == receipt["plan_sha256"] and
            digest(Path(stats.__file__)) == receipt["summary_code_sha256"], "changed plan or scoring code")
    if replay is None:
        designs = stats.load_truth(plan, truth)
        groups, _, _, record = stats.check_raw(plan, digest(plan_path), raw, designs)
        record["truth_hashes"] = {name: d["sha256"] for name, d in designs.items()}
        require(all(receipt[k] == v for k, v in record.items()), "wrong original archive")
        blob = pack(plan, groups)
    else:
        pin = json.loads((ARCHIVE / "local/summary.json").read_bytes())
        blob = replay.read_bytes()
        require(sha256(blob).hexdigest() == pin["draws_sha256"], "changed compact draws")
    groups = unpack(plan, blob)
    tables = analyze(plan, groups)
    check_prior(tables, receipt)
    destination.mkdir(parents=True)
    if replay is None:
        (destination / "draws.csv.gz").write_bytes(blob)
    hashes = {}
    for name, rows in tables.items():
        path = destination / (name + ".csv")
        with path.open("x", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        hashes[path.name] = digest(path)
    summary = dict(source_sha256=digest(Path(__file__)), archive_sha256=digest(ARCHIVE / "summary.json"),
                   plan_sha256=digest(plan_path), draws_sha256=sha256(blob).hexdigest(), tables=hashes,
                   trials=sum(map(len, groups.values())), bootstrap=plan["bootstrap"], new_ci_calls=0)
    if replay is not None:
        require(summary == pin, "replayed tables differ from published results")
    (destination / "summary.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, metavar="DRAWS")
    parser.add_argument("paths", type=Path, nargs="+", metavar="PATH")
    args = parser.parse_args()
    if args.replay is None and len(args.paths) == 4:
        plan, truth, raw, output = args.paths
        run(plan, output, truth=truth, raw=raw)
    elif args.replay is not None and len(args.paths) == 1:
        run(PLAN, args.paths[0], replay=args.replay)
    else:
        parser.error("expected PLAN TRUTH SHARDS OUT or --replay DRAWS OUT")
