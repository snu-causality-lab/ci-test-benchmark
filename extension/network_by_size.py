"""Recompute PC-Stable selection contrasts by sample size and mixed-data comparator."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from extension import network_local as local, network_regret as prior
from extension.kci_dimension_summary import write
from extension.summarize_networks import TYPED_DEFAULT, digest, require


RULES = ("pilot", "local_fixed", "fixed")
ORIGINAL = TYPED_DEFAULT["mixed"]


def scopes(case, kind, n):
    """Group evaluation scores only. Preserve the original training sources."""
    labels = ["all", f"n{n}"]
    if n >= 500:
        labels.append("n_ge_500")
    flagged = case in ("sangiovese", "mehra") and n in (100, 250)
    if flagged:
        labels.append("four")
    else:
        labels.append("other_41")
        if case != "healthcare":
            labels.append("other_36")
    if kind == "mixed":
        labels.extend(("mixed", f"mixed_n{n}"))
        if n >= 500:
            labels.append("mixed_n_ge_500")
        if not flagged:
            labels.append("mixed_other_11")
    return labels


def baselines(kind, panel, evaluation, mixed):
    """Replace only the mixed component of the fixed rule."""
    return {m: evaluation[:, panel.index(m if kind == "mixed" else TYPED_DEFAULT[kind])] for m in mixed}


def cell(scores, kinds, panels, name, n, train):
    kind = kinds[name]
    panel = panels[kind]
    peers = [scores[k, n, train] for k in kinds if k != name and kinds[k] == kind]
    require(len(peers) == 2, "wrong number of peers")
    peer, pilot = (np.mean([p[s] for p in peers], axis=0) for s in ("balanced", "adj_f1"))
    test = scores[name, n, 1-train]["adj_f1"]
    choices = prior.choose(panel, TYPED_DEFAULT[kind], test, scores[name, n, train]["balanced"], peer, pilot)
    return choices, baselines(kind, panel, test, panels["mixed"])


def contrast(left, right):
    """Columns are the original sample followed by paired resamples of whole draws."""
    diff = left - right
    observed = diff[:, 0]
    average = diff.mean(axis=0)
    lo, hi = np.quantile(average[1:], [.025, .975])
    return dict(cells=len(observed), adj_f1=left[:, 0].mean(), reference_f1=right[:, 0].mean(),
                difference=average[0], p025=lo, p975=hi, higher=int(sum(observed > 1e-12)),
                tied=int(sum(abs(observed) <= 1e-12)), lower=int(sum(observed < -1e-12)))


def analyze(plan, scores, previous):
    kinds = {c["id"]: c["panel"] for c in plan["cases"]}
    mixed = plan["panels"]["mixed"]
    contrasts, fixed, cells = [], [], []
    for train, split in enumerate(local.SPLITS):
        groups = defaultdict(list)
        for name, kind in kinds.items():
            for n in plan["n"]:
                choices, baselines_by_test = cell(scores, kinds, plan["panels"], name, n, train)
                for rule in (*RULES, "typed_default"):
                    method, f1 = choices[rule]
                    stored = previous.pop((split, name, n, rule))
                    require(method == stored["methods"] and prior.close(f1[0], stored["adj_f1"]),
                            "changed original choices")
                scores_by_rule = {key: choices[key][1] for key in RULES}
                scores_by_rule.update(baselines_by_test)
                for label in scopes(name, kind, n):
                    groups[label].append(scores_by_rule)
                if kind == "mixed":
                    default = baselines_by_test[ORIGINAL][None, :]
                    for key, values in scores_by_rule.items():
                        method = choices[key][0] if key in RULES else key
                        cells.append(dict(split=split, case=name, n=n, rule=key, methods=method,
                                          **contrast(values[None, :], default)))
        for label, group in groups.items():
            arrays = {k: np.stack([row[k] for row in group]) for k in group[0]}
            for m in mixed:
                meta = dict(split=split, scope=label, mixed=m)
                fixed.append(dict(meta, **contrast(arrays[m], arrays[ORIGINAL])))
                for rule in RULES:
                    contrasts.append(dict(meta, rule=rule, **contrast(arrays[rule], arrays[m])))
    require(not previous and len(cells) == 240, "missing results")
    return dict(contrasts=contrasts, fixed=fixed, cells=cells)


def verify(rows, pin):
    path = local.ARCHIVE / "local/overview.csv"
    require(digest(path) == pin["tables"][path.name], "changed selection summary")
    with path.open(newline="") as f:
        stored = {(r["split"], r["contrast"]): r for r in csv.DictReader(f) if r["scope"] == "all"}
    expected = {"all": 45, "n_ge_500": 27, "four": 4, "other_41": 41, "other_36": 36,
                "mixed": 15, "mixed_n_ge_500": 9, "mixed_other_11": 11}
    for n in (100, 250, 500, 1000, 2000):
        expected[f"n{n}"] = 9
        expected[f"mixed_n{n}"] = 3
    require({r["scope"] for r in rows} == set(expected), "missing group")
    for r in rows:
        require(r["cells"] == expected[r["scope"]], "incorrect group size")
        if r["scope"] == "all" and r["mixed"] == ORIGINAL:
            ref = stored[r["split"], r["rule"] + "_minus_typed_default"]
            for k, field in (("difference", "adj_f1"), ("p025", "adj_f1_reselect_lo"),
                             ("p975", "adj_f1_reselect_hi")):
                require(prior.close(r[k], ref[field]), "different all-target contrast or interval")


def run(scores, output):
    require(not output.exists(), "choose a fresh directory")
    pin = json.loads((local.ARCHIVE / "local/summary.json").read_bytes())
    plan = json.loads(local.PLAN.read_bytes())
    path = local.ARCHIVE / "local/choices.csv"
    require(digest(scores) == pin["draws_sha256"] and digest(local.PLAN) == pin["plan_sha256"]
            and digest(path) == pin["tables"][path.name], "wrong archive, design or previous selections")
    with path.open(newline="") as f:
        previous = {(r["split"], r["case"], int(r["n"]), r["rule"]): r for r in csv.DictReader(f)}
    require(len(previous) == 360, "wrong original choice count")
    draws = local.unpack(plan, scores.read_bytes())
    tables = analyze(plan, local.split_scores(plan, draws), previous)
    verify(tables["contrasts"], pin)
    hashes = {}
    output.mkdir(parents=True)
    for name, rows in tables.items():
        path = output / (name + ".csv")
        write(path, rows)
        hashes[path.name] = digest(path)
    report = dict(code_sha256=digest(Path(__file__)), scores_sha256=digest(scores), plan_sha256=digest(local.PLAN),
                  local_sha256=digest(Path(local.__file__)), regret_sha256=digest(Path(prior.__file__)),
                  comparisons_checked=6, choices_checked=360, bootstrap=plan["bootstrap"],
                  new_ci_calls=0, new_searches=0, tables=hashes)
    (output / "summary.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scores", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.scores, args.output)
