"""Check new samples before comparing both settings under both decision rules."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from extension import parent_repeat as study
from extension.direct_parent_summary import PLAN, archive, compare, prior, scores, write
from extension.summarize_networks import digest, require


def reconstruct(mode, split, j):
    rng = np.random.default_rng(study.seed_for(study.SEED, "data", split, j))
    z = rng.standard_normal((3, 256)).T
    u, v = rng.standard_normal((2, 256))
    a = z[:, 0]
    mu = .85*(np.sin(1.6*a)+.7*(np.cos(a)-np.exp(-.5)))
    x = mu+u
    sign = {"reference": 0, "null": 0, "positive": 1, "negative": -1}[split]
    if mode == "direct":
        y = mu+sign*.55*(np.sin(1.6*x)+.7*(np.cos(x)-np.exp(-.5)))+v
    else:
        y = mu+(sign*.2*u+np.sqrt(1-.04*sign**2)*v)
    return x, y, z


def transfer(read, emit, **kwargs):
    calls, seen, probes = defaultdict(list), set(), 0
    code = study.source()
    for i, (mode, split, start) in enumerate(study.schedule()):
        name = f"parent-repeat/{i:04d}.json"
        payload = read(name)
        record = json.loads(payload)
        samples = record.pop("datasets")
        require(record == dict(mode=mode, split=split, start=start, source=code,
                               versions=study.old.gp.gp.study.PLAN["packages"]), "different source or block")
        for j, sample in zip(range(start, start+study.BLOCK), samples, strict=True):
            data = reconstruct(mode, split, j)
            h = study.data_digest(*data)
            rows = sample.pop("calls")
            require(sample == dict(rep=j, data_sha256=h) and h not in seen, "invalid sample")
            seen.add(h)
            for idx, r in zip(study.order(mode, split, j), rows, strict=True):
                key = study.METHODS[idx]
                prior.validate(r, *key)
                entries = calls[key, mode, split]
                require(len(entries) == j, "wrong trial order")
                entries.append(r)
                if r["status"] == "ok" and j in (0, PLAN["counts"][split]-1):
                    p = study.parent.budget.grid_value(key[0], study.parent.GRID[key], data, (study.SEED, split, j))
                    require(abs(p-r["p"]) < 1e-9 and (p <= .05) == (r["p"] <= .05), "failed repeat")
                    probes += 1
        emit(name, payload)
    require(len(seen) == 4000 and len(calls) == 12 and sum(map(len, calls.values())) == 8000, "incomplete data")
    return calls, probes


def analyze(calls):
    rng = np.random.default_rng(study.BOOT)
    ix = {s: rng.integers(n, size=(PLAN["bootstrap"], n)) for s, n in PLAN["counts"].items()}
    values = {k: np.array([r["p"] for r in rows], float) for k, rows in calls.items()}
    rates, contrasts, panel = [], [], {}
    for key in study.METHODS:
        ref = values[key, "null", "reference"]
        cuts = scores.calibration(ref, ix["reference"])
        for (method, mode, split), p in values.items():
            if method != key or split == "reference":
                continue
            for rule in ("native", "matched"):
                meta = dict(method=key[0], setting=key[1], mechanism=mode, split=split, rule=rule)
                result = scores.rate(meta, p, ix[split], ref, cuts, 2)
                rates.append(result[0])
                panel.setdefault((mode, split, rule), []).append(result)
    for (mode, split, rule), (a, b) in panel.items():
        meta = dict(mechanism=mode, split=split, rule=rule, left="gcm_krr_0.0001", right="kci_median")
        row = scores.contrast(meta, a, b, 1)
        if rule == "matched" and mode != "null" and row["diff"] is not None:
            diff = (a[1][1]-b[1][1])/row["scheduled"]
            row["simultaneous_lo"], row["simultaneous_hi"] = np.quantile(diff, [.00625, .99375])
        contrasts.append(row)
    return rates, contrasts


def verdict(contrasts):
    rows = [r for r in contrasts if r["rule"] == "matched" and r["mechanism"] != "null"]
    require({(r["mechanism"], r["split"]) for r in rows} ==
            {(m, s) for m in ("correlation", "direct") for s in study.old.EFFECTS} and len(rows) == 4,
            "missing contrast")
    if any(r["diff"] is None for r in rows):
        return None
    return all(bool(r["simultaneous_lo"] > 0 if r["mechanism"] == "correlation"
                    else r["simultaneous_hi"] < 0) for r in rows)


def summarize(raw, output, pack=None, verify_dir=None):
    require(not output.exists() and not output.is_symlink(), "use a fresh output")
    if pack is not None:
        require(verify_dir is None and len(list(raw.iterdir())) == 40, "wrong block list")
        calls, probes = archive.pack_archive({"parent-repeat": raw}, pack, transfer)
    else:
        pack = raw
        calls, probes = archive.verify_archive(raw, transfer)
    rates, contrasts = analyze(calls)
    cost = []
    for (key, mode, split), rows in sorted(calls.items()):
        cost.append(dict(method=key[0], setting=key[1], mechanism=mode, split=split, scheduled=len(rows),
                         failed=sum(r["status"] != "ok" for r in rows), warned=sum(r["warnings"] > 0 for r in rows),
                         median_cpu_s=np.median([r["cpu_s"] for r in rows]),
                         median_wall_s=np.median([r["wall_s"] for r in rows]),
                         total_cpu_s=sum(r["cpu_s"] for r in rows), total_wall_s=sum(r["wall_s"] for r in rows),
                         max_worker_mib=max(r["rss_mib"] for r in rows)))
    output.mkdir(parents=True)
    for name, rows in (("rates", rates), ("contrasts", contrasts), ("costs", cost)):
        write(output/f"{name}.csv", rows)
    receipt = dict(source=study.source(), plan=digest(study.DESIGN), analysis=digest(Path(__file__)),
                   scoring=digest(Path(scores.__file__)), archive_sha256=digest(pack), calls=8000, repeats=probes,
                   bootstrap=PLAN["bootstrap"], failed=sum(r["failed"] for r in cost),
                   warned=sum(r["warned"] for r in cost), replicated=verdict(contrasts),
                   tables={p.name: digest(p) for p in output.glob("*.csv")})
    (output/"summary.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    if verify_dir is not None:
        require(compare(verify_dir, output) == 4, "missing table")
    print(receipt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("raw", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--verify-dir", type=Path)
    summarize(**vars(p.parse_args()))
