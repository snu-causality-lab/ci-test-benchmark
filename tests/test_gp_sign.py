import csv
import io
import pytest

from extension import gp_sign, gp_sign_summary as summary


def test_paired_schedule():
    assert [r for i in range(250) for r in gp_sign.pairs(i)] == list(range(2000))
    with pytest.raises((ValueError, AssertionError, RuntimeError)):
        gp_sign.pairs(250)


def test_gp_block_tracks_timeouts_and_rejects_wrong_inputs():
    full, hashes = {}, {3: {}}
    f = io.StringIO()
    writer = csv.writer(f)
    writer.writerow(gp_sign.study.HEADER)
    for r in gp_sign.pairs(0):
        for i in range(2):
            seed = gp_sign.study.signs.method_seed(summary.GP, "null", r)
            status, p = ("TimeoutError", "") if i else ("ok", .3)
            hashes[3][i, "null", r], full[i, r] = f"sample{i}-{r}", f"full{i}-{r}"
            writer.writerow((i, summary.GP, "null", r, hashes[3][i, "null", r], p, status, 60., 60., 128.,
                             0, 0, seed, 3, full[i, r]))
    raw = f.getvalue().encode()
    rows = list(summary.read_block(raw, 0, full, hashes))
    assert len(rows) == 16 and all(r[2] is None for r in rows if r[0])
    for bad in (raw.replace(b"sample0", b"wrong"), raw.replace(b"TimeoutError", b"unknown"),
                raw[:raw.rfind(b"\r\n", 0, -2)], raw + raw.splitlines(keepends=True)[1]):
        with pytest.raises((ValueError, AssertionError, RuntimeError)):
            list(summary.read_block(bad, 0, full, hashes))
