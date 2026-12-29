"""Small format checks for the public trial archive."""

import gzip
from hashlib import sha256
import io
import json
import tarfile

import pytest

from extension import paired_archive as archive


@pytest.mark.parametrize("name,kind", [("../escape", tarfile.REGTYPE),
                                       ("sign-raw/0000.csv", tarfile.SYMTYPE),
                                       ("sign-raw/0000.csv", tarfile.LNKTYPE)])
def test_reject_unexpected_member_before_writing(tmp_path, monkeypatch, name, kind):
    monkeypatch.setattr(archive.signs, "schedule", lambda: [("null", 0)])
    monkeypatch.setattr(archive.signs, "source", lambda: "a" * 64)
    path = tmp_path / "unsafe.tar.gz"
    with tarfile.open(path, "w:gz") as stream:
        entry = tarfile.TarInfo(name)
        entry.type = kind
        if kind != tarfile.REGTYPE:
            entry.linkname = "../escape"
        entry.size = 1
        stream.addfile(entry, io.BytesIO(b"x"))
    with pytest.raises(ValueError, match="unexpected archive member"):
        archive.verify(path, tmp_path / "out")
    assert not (tmp_path / "out").exists() and not (tmp_path / "escape").exists()


def test_redacted_archive_reproduces_hashes_and_rejects_extra_fields(tmp_path, monkeypatch):
    signs, graphs = archive.signs, archive.graphs
    monkeypatch.setattr(signs, "schedule", lambda: [("null", 0)])
    monkeypatch.setattr(signs, "source", lambda: "a" * 64)
    monkeypatch.setitem(signs.PLAN, "block", 1)
    monkeypatch.setitem(signs.PLAN, "methods", ["gcm_linear"])
    task = next(iter(graphs.schedule()))
    monkeypatch.setattr(graphs, "schedule", lambda: [task])
    monkeypatch.setattr(graphs, "source", lambda: "b" * 64)
    sign = tmp_path / "sign"
    graph = tmp_path / "graph"
    sign.mkdir()
    graph.mkdir()
    seed = signs.method_seed("gcm_linear", "null", 0)
    data = (",".join(signs.HEADER) + "\n" + "".join(
        f"{i},gcm_linear,null,0,{'c' * 64},0.25,ok,0.1,0.1,5,0,0,{seed}\n" for i in (0, 1))).encode()
    (sign / "0000.csv").write_bytes(data)
    meta = dict(mode="sign-extension", source=signs.source(), task=["null", 0], python="3.11.18",
                packages={**signs.PLAN["packages"], "scikit-learn": "1.6.1"},
                sha256=sha256(data).hexdigest(), host="private-host")
    (sign / "0000.json").write_text(json.dumps(meta))
    searches = [dict(alpha=a, trace=[], status="ok", edges=[], colliders=[], queries_by_order=[],
                     separators=[], cpu_s=1., wall_s=1., rss_mib=100., warning_count=0)
                for a in graphs.PLAN["alphas"]]
    record = dict(**task, shard=0, searches=searches, manifest=archive.digest(graphs.MANIFEST),
                  source=graphs.source(), data_sha256="d" * 64, arcs=[], python="3.11.18", versions=graphs.PINS)
    path = graph / "0000.json.gz"
    with gzip.open(path, "xt", compresslevel=6) as stream:
        json.dump(record, stream, separators=(",", ":"))
    first, second = tmp_path / "first.tar.gz", tmp_path / "second.tar.gz"
    report = archive.pack(sign, graph, first)
    assert b"private-host" not in gzip.decompress(first.read_bytes())
    output = tmp_path / "new"
    assert archive.verify(first, output) == report
    assert (output / "graph-raw/0000.json.gz").read_bytes() == path.read_bytes()
    sidecar = (output / "sign-raw/0000.json").read_bytes()
    assert json.loads(sidecar) == dict(meta, host="redacted")
    assert archive.pack(output / "sign-raw", output / "graph-raw", second) == report
    assert first.read_bytes() == second.read_bytes()
    for suite in ("sign-extension", "nonlinear-graphs"):
        (tmp_path / suite).mkdir()
    sign_receipt = dict(ordered_sha256=sha256(sha256(data).digest()).hexdigest(),
                        metadata_sha256=sha256(sha256(sidecar).digest()).hexdigest())
    (tmp_path / "sign-extension/summary.json").write_text(json.dumps(sign_receipt))
    table = f"shard,sha256,data_sha256\n0,{archive.digest(path)},{record['data_sha256']}\n"
    table_hash = sha256(table.encode()).hexdigest()
    receipt = tmp_path / "nonlinear-graphs/summary.json"
    receipt.write_text(json.dumps({"tables": {"shards.csv": table_hash}}))
    assert archive.verify(first, results=tmp_path) == report
    receipt.write_text(json.dumps({"tables": {"shards.csv": "bad"}}))
    with pytest.raises(ValueError, match="graph receipt"):
        archive.verify(first, results=tmp_path)
    (sign / "0000.json").write_text(json.dumps(dict(meta, unknown="private")))
    with pytest.raises(ValueError, match="metadata"):
        archive.pack(sign, graph, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
