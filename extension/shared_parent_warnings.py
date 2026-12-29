"""Repeat all shared-parent RCIT and RCoT calls to identify warning categories."""
import argparse
from collections import Counter
import json
from pathlib import Path
import warnings

from causallearn.utils.RCIT.RCIT import RCIT  # noqa: F401

from ci_benchmark.runner import data_digest
from extension import paired_archive as archive, shared_parent as study
from extension.summarize_networks import digest, require

PARTS = 24


def replay(data, split, rep, row):
    with warnings.catch_warnings(record=True) as notices:
        warnings.simplefilter("always")
        value = float(study.evaluate(row["method"], row["setting"], data, split, rep))
    require(row["status"] == "ok" and abs(row["p"] - value) <= 1e-10
            and (row["p"] <= .05) == (value <= .05), "p-value mismatch")
    names = {w.category.__name__ for w in notices}
    require(len(names) == row["warnings"] == 1, "warning count mismatch")
    sites = Counter((w.category.__name__, Path(w.filename).name, w.lineno) for w in notices)
    return value == row["p"], sites


def run(raw, out, index):
    require(0 <= index < PARTS and len(study.ng.os.sched_getaffinity(0)) == 1
            and all(study.ng.version(k) == v for k, v in study.ng.PINS.items()), "check index and runtime")
    pin = json.loads((study.ROOT / "results/shared-parent/summary.json").read_bytes())
    require(digest(raw) == pin["archive_sha256"] and study.source() == pin["source"], "wrong archive or code")
    calls, exact, sites = Counter(), Counter(), Counter()

    def transfer(read, emit, results=None):
        for i, (split, start) in enumerate(study.schedule()):
            block = read(f"shared-parent/{i:04d}.json")
            if i % PARTS != index:
                continue
            records = json.loads(block)
            require((records["split"], records["start"]) == (split, start), "unexpected split")
            for dataset in records["datasets"]:
                rep = dataset["rep"]
                data = study.draw(split, rep, dataset["omega"], dataset["dz"])
                require(data_digest(*data) == dataset["data_sha256"], "changed sample")
                for a in data:
                    a.setflags(write=False)
                for row in dataset["calls"]:
                    method = row["method"]
                    if method in ("rcit", "rcot"):
                        same, found = replay(data, split, rep, row)
                        calls[method] += 1
                        exact[method] += int(same)
                        for key, n in found.items():
                            sites[(method, *key)] += n

    archive.verify_archive(raw, transfer)
    require(calls == {"rcit": 2000, "rcot": 2000}, "unexpected call count")
    result = dict(index=index, archive=pin["archive_sha256"], script=digest(Path(__file__)),
                  calls=calls, exact=exact, sites=[[*k, v] for k, v in sorted(sites.items())])
    out.mkdir(exist_ok=True, parents=True)
    with (out / f"{index:02d}.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("index", type=int)
    run(**vars(parser.parse_args()))
