"""Pair archived GCM and KCI calls with WGCM on identical shared-parent samples."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

import numpy as np

from extension import direct_parent_summary as old, weighted_parent as study
from extension.direct_parent_summary import PLAN, archive, compare, prior, scores, write
from extension.summarize_networks import digest, require

WG = ("wgcm", "gam_author")
OTHERS = (old.LEFT, old.RIGHT)


def baseline(archives):
    values, _, pins, seen = old.baseline(archives)
    folder = old.OLD/"direct"
    receipt = json.loads((folder/"summary.json").read_bytes())
    path = archives/"direct-parent-v2.17.0.tar.gz"
    pins[path.name] = digest(path)
    require(pins[path.name] == receipt["archive_sha256"]
            and digest(folder/"rates.csv") == receipt["tables"]["rates.csv"], "changed direct evidence")
    with (folder/"rates.csv").open(newline="") as f:
        published = {((r["method"], r["setting"]), r["mechanism"], r["split"], r["rule"]):
                     (int(r["rejections"]), float(r["cutoff"])) for r in csv.DictReader(f)}
    by_mode = {(k, "null" if s in ("reference", "null") else "correlation", s): p
               for (k, s), p in values.items() if k in OTHERS}
    for key in OTHERS:
        for s in study.direct.EFFECTS:
            by_mode[key, "direct", s] = np.full(PLAN["counts"][s], np.nan)

    def transfer(read, emit, **kwargs):
        for i, (split, start) in enumerate(study.direct.schedule()):
            record = json.loads(read(f"direct-parent/{i:04d}.json"))
            require(record["split"] == split and record["start"] == start, "wrong direct block")
            for j, sample in enumerate(record["datasets"], start):
                h = study.data_digest(*old.reconstruct(split, j))
                require(sample["rep"] == j and sample["data_sha256"] == h and h not in seen,
                        "unexpected direct data")
                seen.add(h)
                for r in sample["calls"]:
                    key = r["method"], r["setting"]
                    if key in OTHERS:
                        p = by_mode[key, "direct", split]
                        require(np.isnan(p[j]) and r["status"] == "ok", "missing direct call")
                        p[j] = r["p"]

    archive.verify_archive(path, transfer)
    require(len(seen) == 4000 and len(published) == 240
            and all(np.isfinite(v).all() for v in by_mode.values()), "incomplete baseline")
    return by_mode, published, pins, seen


def validate(row, j, split, fingerprint):
    call = row.copy()
    require((call.pop("rep"), call.pop("seed"), call.pop("data_sha256")) ==
            (j, study.seed(split, j), fingerprint), "wrong pairing or seed")
    old.validate(dict(call, method=WG[0], setting=WG[1]), WG, split, j)


def analyze(values, published):
    rng = np.random.default_rng(PLAN["bootstrap_seed"])
    draws = {s: rng.integers(n, size=(PLAN["bootstrap"], n)) for s, n in PLAN["counts"].items()}
    rates, contrasts, panel = [], [], {}
    for key in (WG, *OTHERS):
        ref = values[key, "null", "reference"]
        cuts = scores.calibration(ref, draws["reference"])
        for split in scores.EVALUATION:
            modes = ("null",) if split == "null" else ("correlation", "direct")
            for mode in modes:
                for rule in ("native", "matched"):
                    meta = dict(method=key[0], setting=key[1], mechanism=mode, split=split, rule=rule)
                    p = values[key, mode, split]
                    result = scores.rate(meta, p, draws[split], ref, cuts, 3)
                    row = result[0]
                    rates.append(row)
                    if key == WG:
                        panel[mode, split, rule] = result
                        continue
                    require((row["rejections"], row["cutoff"]) == published[key, mode, split, rule],
                            "original rate or threshold changed")
                    left = panel[mode, split, rule]
                    labels = dict(mechanism=mode, split=split, rule=rule, left="_".join(WG), right="_".join(key))
                    pair = scores.contrast(labels, left, result, 2)
                    if rule == "matched" and mode == "direct" and pair["diff"] is not None:
                        diff = (left[1][1]-result[1][1])/pair["scheduled"]
                        pair["simultaneous_lo"], pair["simultaneous_hi"] = np.quantile(diff, [.00625, .99375])
                    contrasts.append(pair)
    return rates, contrasts


def summarize(raw, output, archives, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh directory")
    values, published, pins, remaining = baseline(archives)
    calls, failures, warnings = defaultdict(list), Counter(), Counter()
    schedule = study.schedule()

    def transfer(read, emit, **kwargs):
        for i, (mode, split, start) in enumerate(schedule):
            name = f"weighted-parent/{i:04d}.json"
            payload = read(name)
            block = json.loads(payload)
            rows = block.pop("calls")
            require(block == study.metadata(mode, split, start), "wrong block or source")
            for j, row in zip(range(start, start+study.BLOCK), rows, strict=True):
                data = (old.reconstruct(split, j) if mode == "direct"
                        else prior.reconstruct(split, j, 1.6, 3))
                h = study.data_digest(*data)
                validate(row, j, split, h)
                require(h in remaining and len(calls[mode, split]) == j, "unpaired trial")
                remaining.remove(h)
                calls[mode, split].append(row)
                warnings.update(row["warning_counts"])
                if row["status"] != "ok":
                    failures[row["status"]] += 1
            emit(name, payload)

    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == len(schedule), "wrong raw files")
        archive.pack_archive({"weighted-parent": raw}, pack, transfer)
    else:
        if verify_dir is not None:
            require(digest(raw) == json.loads((verify_dir/"summary.json").read_bytes())["archive_sha256"],
                    "wrong trial archive")
        archive.verify_archive(raw, transfer)
        pack = raw
    require(not remaining and len(calls) == 6, "missing paired data")
    costs = []
    for (mode, split), rows in calls.items():
        values[WG, mode, split] = np.array([r["p"] for r in rows], float)
        cost = old.costs((WG, split), rows)
        del cost["convergence"]
        costs.append(dict(mechanism=mode, **cost))
    rates, contrasts = analyze(values, published)
    output.mkdir(parents=True)
    for name, rows in (("rates", rates), ("contrasts", contrasts), ("costs", costs)):
        write(output/f"{name}.csv", rows)
    report = dict(source=study.source(), analysis=digest(Path(__file__)), archive_sha256=digest(pack), inputs=pins,
                  dependencies={m.__name__: digest(Path(m.__file__)) for m in (old, archive, prior, scores)},
                  calls=4000, bootstrap=PLAN["bootstrap"], previous_rates=20, failures=failures, warnings=warnings,
                  tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing outputs")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("archives", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
