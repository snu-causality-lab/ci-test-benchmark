"""Pack, verify or extract the paired sign and graph trials without machine identities."""

import argparse
import csv
import gzip
from hashlib import file_digest, sha256
import io
import json
from math import isfinite
from pathlib import Path
import re
import tarfile
from tempfile import TemporaryDirectory
import zlib

from extension import nonlinear_graphs as graphs, sign_extension as signs
from extension.summarize_networks import digest, require


MAX_BYTES = 16 * 1024**2
ERRORS = {"FloatingPointError", "ArithmeticError", "LinAlgError", "OverflowError",
          "ZeroDivisionError", "ValueError", "RuntimeError"}


def version(text):
    return isinstance(text, str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", text)


def sign_data(data, task):
    split, start = task
    expected = {(i, m, split, rep): signs.method_seed(m, split, rep)
                for i in range(len(signs.PLAN["cases"])) for m in signs.PLAN["methods"]
                for rep in range(start, start + signs.PLAN["block"])}
    validate_trials(data, signs.HEADER, expected)


def validate_trials(data, header, expected):
    """Only the runner's columns and scheduled numeric observations may leave the compute host."""
    remaining = expected.copy()
    rows = csv.DictReader(io.StringIO(data.decode("ascii")), quoting=csv.QUOTE_NONE)
    require(tuple(rows.fieldnames) == header, "unknown trial columns")
    for row in rows:
        require(None not in row and None not in row.values(), "unexpected trial data")
        key = int(row["case"]), row["method"], row["split"], int(row["rep"])
        require(key in remaining, "unknown or duplicate trial")
        require(re.fullmatch("[0-9a-f]{64}", row["data_sha256"])
                and int(row["method_seed"]) == remaining.pop(key), "bad trial identifiers")
        require((row["status"] == "ok" and 0 <= float(row["p"]) <= 1)
                or (row["status"] in ERRORS and row["p"] == ""), "invalid trial outcome")
        for name in ("cpu_s", "wall_s", "peak_mib", "warnings", "convergence"):
            require(0 <= float(row[name]) < float("inf"), "invalid trial resource record")
    require(not remaining, "missing trials")


def sign_metadata(data, task, source, csv_hash, packing, *, mode="sign-extension", pins=None):
    pins = signs.PLAN["packages"] if pins is None else pins
    meta = json.loads(data)
    packages = meta["packages"]
    require(set(packages) == {*pins, "scikit-learn"}
            and all(packages[k] == v for k, v in pins.items())
            and version(packages["scikit-learn"]) and version(meta["python"]), "invalid package versions")
    expected = dict(task=list(task), mode=mode, source=source, sha256=csv_hash,
                    python=meta["python"], packages=packages, host="redacted")
    require(set(meta) == set(expected) and dict(meta, host="redacted") == expected, "invalid sign metadata")
    clean = json.dumps(expected).encode()
    require(packing or data == clean, "noncanonical or unredacted sign metadata")
    return clean


def numeric(value):
    if isinstance(value, list):
        return all(map(numeric, value))
    return value is None or (type(value) in (int, float) and isfinite(value))


def graph_payload(data, index):
    """Keep the exact gzip bytes for the published hashes and reject private header fields."""
    filename = f"{index:04d}.json\0".encode()
    require(len(data) >= 10 and (data[3] == 0 or (data[3] == 8 and data.startswith(filename, 10))),
            "unexpected gzip metadata")
    decoder = zlib.decompressobj(31)
    raw = decoder.decompress(data, MAX_BYTES)
    require(decoder.eof and not decoder.unused_data, "oversized or concatenated graph record")
    record = json.loads(raw)
    require(json.dumps(record, separators=(",", ":"), allow_nan=False).encode() == raw, "noncanonical graph JSON")
    return record


def graph_data(data, index, task, source, manifest):
    record = graph_payload(data, index)
    searches = record.pop("searches")
    require(numeric(record.pop("arcs")) and version(record.pop("python")), "unexpected graph metadata")
    fingerprint = record.pop("data_sha256")
    require(re.fullmatch("[0-9a-f]{64}", fingerprint)
            and record == dict(shard=index, **task, source=source, manifest=manifest, versions=graphs.PINS),
            "invalid graph header")
    require([s["alpha"] for s in searches] == graphs.PLAN["alphas"], "wrong alpha schedule")
    for search in searches:
        fields = {"alpha", "trace", "wall_s", "cpu_s", "rss_mib", "warning_count"}
        status = search.pop("status")
        if status == "ok":
            fields.update(("edges", "colliders", "separators", "queries_by_order"))
        elif status == "method_error":
            require(search.pop("error") in ERRORS, "unexpected graph error")
        else:
            require(status == "QueryLimit", "unexpected graph status")
        require(set(search) == fields and all(map(numeric, search.values())), "unexpected graph data")
    return fingerprint


def transfer(read, write, *, packing=False, results=None):
    """Drive both directions from the frozen schedules. Never extract an archive-supplied path."""
    source = signs.source()
    ordered, metadata = sha256(), sha256()
    for i, task in enumerate(signs.schedule()):
        name = f"sign-raw/{i:04d}"
        data = read(name + ".csv")
        sign_data(data, task)
        checksum = sha256(data)
        clean = sign_metadata(read(name + ".json"), task, source, checksum.hexdigest(), packing)
        ordered.update(checksum.digest())
        metadata.update(sha256(clean).digest())
        write(name + ".csv", data)
        write(name + ".json", clean)
    # Reconstruct the exact input table published by nonlinear_graphs_summary.
    graph_hash = sha256(b"shard,sha256,data_sha256\n")
    source, manifest = graphs.source(), digest(graphs.MANIFEST)
    for i, task in enumerate(graphs.schedule()):
        name = f"graph-raw/{i:04d}.json.gz"
        data = read(name)
        fingerprint = graph_data(data, i, task, source, manifest)
        graph_hash.update(f"{i},{sha256(data).hexdigest()},{fingerprint}\n".encode())
        write(name, data)
    if results is not None:
        sign = json.loads((results / "sign-extension/summary.json").read_bytes())
        graph = json.loads((results / "nonlinear-graphs/summary.json").read_bytes())
        require(sign["ordered_sha256"] == ordered.hexdigest() and sign["metadata_sha256"] == metadata.hexdigest(),
                "sign receipt mismatch")
        require(graph["tables"]["shards.csv"] == graph_hash.hexdigest(), "graph receipt mismatch")
    return dict(ordered_sha256=ordered.hexdigest(), metadata_sha256=metadata.hexdigest(),
                graph_shards_sha256=graph_hash.hexdigest())


def pack(sign, graph, archive, results=None):
    return pack_archive({"sign-raw": sign, "graph-raw": graph}, archive, transfer, results)


def pack_archive(roots, archive, transfer, results=None):
    def read(name):
        suite, filename = name.split("/")
        path = roots[suite] / filename
        require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_BYTES, "invalid input file")
        return path.read_bytes()

    def write(name, data):
        member = tarfile.TarInfo(name)
        member.size = len(data)
        dest.addfile(member, io.BytesIO(data))

    require(not archive.exists(), "choose a fresh archive")
    with TemporaryDirectory(dir=archive.parent) as temporary:
        partial = Path(temporary) / "trials"
        with partial.open("xb") as stream, gzip.GzipFile("", "wb", fileobj=stream, mtime=0) as out:
            with tarfile.open(fileobj=out, mode="w|", format=tarfile.USTAR_FORMAT) as dest:
                report = transfer(read, write, packing=True, results=results)
        archive.hardlink_to(partial)
    return report


def verify(archive, output=None, results=None):
    return verify_archive(archive, transfer, output, results)


def verify_archive(archive, transfer, output=None, results=None):
    """Check every member before making an optional extraction visible."""
    def read(name):
        member = source.next()
        require(member is not None and member.name == name and member.type == tarfile.REGTYPE
                and not member.pax_headers and member.offset_data == member.offset + 512
                and 0 < member.size <= MAX_BYTES, "unexpected archive member")
        return source.extractfile(member).read()

    def write(name, data):
        if output is not None:
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)

    require(output is None or not (output.exists() or output.is_symlink()), "choose a fresh extraction directory")
    with TemporaryDirectory(dir=output.parent if output is not None else None) as temporary:
        staging = Path(temporary) / "records"
        with tarfile.open(archive, "r|gz") as source:
            report = transfer(read, write, results=results)
            require(source.next() is None, "unexpected extra member")
        if output is not None:
            staging.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for cmd, arguments in (("pack", ("sign", "graph", "archive")), ("verify", ("archive",)),
                           ("extract", ("archive", "output"))):
        command = commands.add_parser(cmd)
        for arg in arguments:
            command.add_argument(arg, type=Path)
        command.add_argument("--results", type=Path, help="Check against the two published summary.json files")
    args = parser.parse_args()
    if args.command == "pack":
        report = pack(args.sign, args.graph, args.archive, args.results)
    else:
        report = verify(args.archive, getattr(args, "output", None), args.results)
    with args.archive.open("rb") as archive:
        report["archive_sha256"] = file_digest(archive, "sha256").hexdigest()
    print(json.dumps(report, sort_keys=True))
