"""Read the exact p-value streams behind the configuration guide."""

from collections import defaultdict
import csv
import gzip
import json

from extension import build_method_profiles as guide
from extension.summarize_networks import check_raw, digest, load_truth, require


NETWORK = "External networks"
ARCHIVES = {
    "holdout": ("Holdout", "holdout-frozen/verification.json"),
    "extension": ("Extension", "extension-accuracy/verification.json"),
    "categorical": ("Categorical replay", "extension-categorical/accuracy-verified.json"),
    "gfcm": ("GFCM/FFCI", "gfcm-ffci/accuracy/verification.json"),
    "typed": ("Typed", "typed-mixed/accuracy-verification.json"),
}
CATALOG = "results/typed-mixed/catalog/implementations.csv"


def read(name):
    return json.loads((guide.ROOT / name).read_text(encoding="utf8"))


def standalone(directory, name):
    suite, path = ARCHIVES[name]
    receipt = read("results/" + path)
    if name == "categorical":
        files = {f"part-{int(i):03d}": info["corrected"] for i, info in receipt["shards"].items()}
    else:
        files = receipt["raw_shards"]
    for part, info in files.items():
        if name == "extension" and part in ("part-003", "part-004"):
            continue  # Those cases use the corrected categorical shards instead.
        raw = directory / (part + ".csv")
        require(digest(raw) == info["csv_sha256"], f"Archive mismatch for {suite} {part}")
        grouped = defaultdict(lambda: defaultdict(dict))
        paired = {}
        with raw.open(encoding="utf8", newline="") as source:
            for row in csv.DictReader(source):
                case, method, rep = row["case"], row["method"], int(row["replicate"])
                variant = row["split"], row["alternative"], float(row["strength"])
                values = grouped[case, method][variant]
                dataset_id = case, variant, rep
                data_hash = row["data_sha256"]
                require(rep not in values and data_hash and paired.setdefault(dataset_id, data_hash) == data_hash,
                        f"Unpaired or duplicate observations in {suite} {part}")
                values[rep] = float(row["pvalue"]) if row["status"] == "ok" else None
        for (case, method), variants in sorted(grouped.items()):
            row = dict(suite=suite, case=case, method=method, alternatives=[])
            for (split, outcome, strength), values in sorted(variants.items()):
                p = [values[i] for i in range(len(values))]
                if split == "alternative":
                    row["alternatives"].append([outcome, str(strength), p])
                else:
                    row[split] = p
            yield row


def network(directory, plan):
    archived = read("results/networks/summary.json")
    truth = load_truth(plan, directory / "prepared/truth")
    groups, _, _, receipt = check_raw(plan, archived["plan_sha256"], directory / "raw", truth, keep_fixed_p=True)
    require(all(archived[k] == v for k, v in receipt.items())
            and archived["truth_hashes"] == {k: v["sha256"] for k, v in truth.items()},
            "Network archive differs from the published inputs")
    for (case, n, method), rows in sorted(groups.items()):
        yield dict(suite=NETWORK, case=case, n=n, method=method,
                   null=[r["null_p"] for r in rows],
                   alternatives=[["fixed query bank", "", [r["alt_p"] for r in rows]]])


def streams(args, plan):
    manifest_hash = digest(args.manifest)
    paths = [getattr(args, name) for name in (*ARCHIVES, "networks")]
    if args.replay:
        require(not any(paths) and args.export is None, "Choose either source archives or replay")
        with gzip.open(args.replay, "rt", encoding="utf8") as stream:
            payload = json.load(stream)
        require(payload["manifest_sha256"] == manifest_hash, "Different stability protocol")
        return payload["streams"]
    require(all(paths), "Provide all six archive locations or a compact replay file")
    rows = [row for name in ARCHIVES for row in standalone(getattr(args, name), name)]
    rows.extend(network(args.networks, plan))
    return rows


def export(rows, manifest, path):
    # Whitelisted fields come from the extraction above. Exclude host, clock and user details.
    data = json.dumps(dict(manifest_sha256=digest(manifest), streams=rows),
                      sort_keys=True, separators=(",", ":"), allow_nan=False)
    with path.open("xb") as out:
        with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as stream:
            stream.write(data.encode("utf8"))
