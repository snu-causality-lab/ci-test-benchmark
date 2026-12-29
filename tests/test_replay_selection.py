from hashlib import sha256

import pytest

from extension.replay_selection import ASSETS, compare, verify_inputs


def test_pinned_archive_set(tmp_path):
    lines = []
    for name in sorted(ASSETS):
        data = name.encode()
        lines.append(f"{sha256(data).hexdigest()}  {name}")
        (tmp_path / name).write_bytes(data)
    pin = tmp_path / "SHA256SUMS"
    pin.write_text("\n".join(lines))
    verify_inputs(tmp_path, pin)
    for bad in (lines[:-1], lines + lines[:1], lines + ["0  ../unexpected"]):
        pin.write_text("\n".join(bad))
        with pytest.raises(ValueError):
            verify_inputs(tmp_path, pin)
    pin.write_text("\n".join(lines))
    (tmp_path / name).write_text("changed")
    with pytest.raises(ValueError):
        verify_inputs(tmp_path, pin)


def test_replay_requires_complete_and_unchanged_tables(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    (a / "rates.csv").write_bytes(b"rates")
    (a / "README.md").write_bytes(b"documentation")
    with pytest.raises(ValueError):
        compare(a, b)
    (b / "rates.csv").write_bytes(b"rates")
    assert compare(a, b) == 1
    (b / "rates.csv").write_bytes(b"changed")
    with pytest.raises(ValueError):
        compare(a, b)
