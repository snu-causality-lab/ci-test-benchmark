"""Package, verify or extract the v2.4 direction trials and collider-rule traces."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path

from extension import collider_rules as rules, direction, paired_archive as archive
from extension.summarize_networks import digest, require


def validate_majority(data, spec, source, manifest):
    shard, task, checksum, alpha = spec
    record = archive.graph_payload(data, shard)
    header = dict(shard=shard, graph_id=task["graph_id"], method=task["method"], model=task["model"],
                  alpha=alpha, original=checksum, source=source, manifest=manifest)
    fields = {"status", "extra", "trace", "colliders", "ambiguous", "cpu_s", "wall_s", "rss_mib", "warning_count"}
    require(record.keys() == header.keys() | fields and all(record[k] == v for k, v in header.items()),
            "unexpected collider fields or source")
    require(all(isinstance(record[key], list) for key in ("trace", "colliders", "ambiguous")),
            "unexpected collider data")
    for key in ("cpu_s", "wall_s", "rss_mib", "warning_count", "extra"):
        value = record[key]
        require(type(value) in (int, float) and 0 <= value < float("inf"), "invalid resource measurement")
    require(type(record["warning_count"]) is int and type(record["extra"]) is int
            and record["extra"] <= len(record["trace"]), "invalid call counts")

    def vertices(a, b, z):
        ids = [a, b, *z]
        return (all(type(v) is int and 0 <= v < task["nodes"] for v in ids)
                and len(set(ids)) == len(ids) and a < b)

    failed = False
    for a, b, z, p in record["trace"]:
        require(vertices(a, b, z) and len(z) <= rules.PLAN["depth"] and z == sorted(z), "invalid query")
        require(p is None or (type(p) in (int, float) and 0 <= p <= 1), "invalid response")
        failed |= p is None
    require(record["status"] == ("method_error" if failed else "ok"), "inconsistent trace status")
    triples = record["colliders"] + record["ambiguous"]
    require((not failed or not triples) and all(vertices(a, b, [v]) for a, v, b in triples)
            and len(set(map(tuple, triples))) == len(triples), "invalid collider decisions")


def transfer(read, write, *, packing=False, results=None):
    ordered, metadata, majority = sha256(), sha256(), sha256()
    source = direction.source()
    for index, (i, start) in enumerate(direction.schedule()):
        name = f"directions/{index:04d}"
        data = read(name + ".csv")
        expected = {(i, m, s, r): direction.method_seed(i, m, s, r)
                    for m in direction.PLAN["methods"] for s in direction.PLAN["splits"]
                    for r in range(start, start + direction.PLAN["block"])}
        archive.validate_trials(data, direction.HEADER, expected)
        checksum = sha256(data)
        clean = archive.sign_metadata(read(name + ".json"), (i, start), source, checksum.hexdigest(), packing,
                                      mode="direction", pins=direction.PLAN["packages"])
        ordered.update(checksum.digest())
        metadata.update(sha256(clean).digest())
        write(name + ".csv", data)
        write(name + ".json", clean)
    source, manifest = digest(Path(rules.__file__)), digest(rules.MANIFEST)
    for spec in rules.inputs():
        name = f"majority/{spec[0]:04d}.json.gz"
        data = read(name)
        validate_majority(data, spec, source, manifest)
        majority.update(sha256(data).digest())
        write(name, data)
    if results is not None:
        first = json.loads((results / "direction/summary.json").read_bytes())
        second = json.loads((results / "collider-rules/summary.json").read_bytes())
        require(first["ordered_sha256"] == ordered.hexdigest()
                and first["metadata_sha256"] == metadata.hexdigest(), "direction receipt mismatch")
        require(second["ordered_sha256"] == majority.hexdigest(), "collider receipt mismatch")
    return dict(ordered_sha256=ordered.hexdigest(), metadata_sha256=metadata.hexdigest(),
                majority_ordered_sha256=majority.hexdigest())


def pack(directions, majority, path, results=None):
    return archive.pack_archive({"directions": directions, "majority": majority}, path, transfer, results)


def verify(path, output=None, results=None):
    return archive.verify_archive(path, transfer, output, results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd, arguments in (("pack", ("directions", "majority", "archive")), ("verify", ("archive",)),
                           ("extract", ("archive", "output"))):
        command = commands.add_parser(cmd)
        for arg in arguments:
            command.add_argument(arg, type=Path)
        command.add_argument("--results", type=Path, help="Compare with direction and collider-rules receipts")
    args = parser.parse_args()
    if args.command == "pack":
        report = pack(args.directions, args.majority, args.archive, args.results)
    else:
        report = verify(args.archive, getattr(args, "output", None), args.results)
    with args.archive.open("rb") as stream:
        report["archive_sha256"] = file_digest(stream, "sha256").hexdigest()
    print(json.dumps(report, sort_keys=True))
