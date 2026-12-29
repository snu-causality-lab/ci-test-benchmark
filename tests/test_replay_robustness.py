"""Fail closed on swapped archives, reused outputs and changed analysis records."""

from hashlib import sha256

import pytest

from extension import replay_robustness as replay


def test_replay_checks_both_archives_before_extracting(monkeypatch, tmp_path):
    monkeypatch.setattr(replay, "ROOT", tmp_path)
    first, second = tmp_path / "download1", tmp_path / "download2"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    for folder, name, data in (("direction", "ci-robustness-v2.4.0.tar.gz", b"first"),
                               ("nonlinear-graphs", "ci-paired-v2.3.0.tar.gz", b"second")):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "SHA256SUMS").write_text(f"{sha256(data).hexdigest()}  {name}\n")
    work = tmp_path / "work"
    with pytest.raises(ValueError, match="wrong archive for direction"):
        replay.replay(second, first, work)
    with pytest.raises(ValueError, match="wrong archive for nonlinear-graphs"):
        replay.replay(first, first, work)
    assert not work.exists()
    work.mkdir()
    with pytest.raises(ValueError, match="fresh"):
        replay.replay(first, second, work)


def test_comparison_includes_checks_and_ols(monkeypatch, tmp_path):
    root, work = tmp_path / "results", tmp_path / "work"
    monkeypatch.setattr(replay, "ROOT", root)
    for folder, names in replay.OUTPUTS.items():
        for base in (root, work):
            (base / folder).mkdir(parents=True, exist_ok=True)
            for name in names:
                (base / folder / name).write_bytes(b"same")
    replay.compare(work)
    for name in ("direction/independent.json", "collider-rules/summary.json",
                 "collider-rules/checks/decomposition.csv", "sign-extension/ols.csv"):
        (work / name).write_bytes(b"changed")
        with pytest.raises(ValueError, match="mismatch"):
            replay.compare(work)
        (work / name).write_bytes(b"same")
