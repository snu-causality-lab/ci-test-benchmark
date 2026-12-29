from hashlib import sha256

import pytest

from extension import replay_diagnostics as replay


def test_combined_receipts_cover_every_input_once(tmp_path):
    names = [replay.CONTROLS, replay.DIRECTION, replay.SCORES, replay.SCREEN, replay.EXTENDED, replay.ANSWERS]
    receipt = tmp_path / "SHA256SUMS"
    rows = []
    for name in names:
        data = name.encode()
        (tmp_path / name).write_bytes(data)
        rows.append(f"{sha256(data).hexdigest()}  {name}")
    receipt.write_text("\n".join(rows + ["unused  unused.csv"]))
    assert set(replay.pins(tmp_path, [receipt])) == set(names)
    with pytest.raises(ValueError, match="duplicate"):
        replay.pins(tmp_path, [receipt, receipt])
    (tmp_path / names[0]).write_bytes(b"changed")
    with pytest.raises(ValueError, match="wrong archive"):
        replay.pins(tmp_path, [receipt])
    receipt.write_text("\n".join(rows[1:]))
    with pytest.raises(ValueError, match="missing"):
        replay.pins(tmp_path, [receipt])


def test_readme_cites_the_release_in_the_software_metadata():
    metadata = (replay.RESULTS.parent / "CITATION.cff").read_text()
    version = next(line.split()[1] for line in metadata.splitlines() if line.startswith("version: "))
    url = next(line.split('"')[1] for line in metadata.splitlines() if line.startswith("url: "))
    assert url.endswith(f"/releases/tag/v{version}")
    readme = (replay.RESULTS.parent / "README.md").read_text()
    assert f"[version {version}]({url})" in readme
