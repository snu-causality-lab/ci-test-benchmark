import pytest

from extension.edge_changes import compare


def test_transition_counts_and_both_paths():
    old = dict(status="ok", alpha=.1, edges=[[1, 2], [0, 2]], separators=[[0, 1, []]])
    new = dict(status="ok", alpha=.1, edges=[[0, 1]], separators=[[0, 2, []], [1, 2, [0]]])
    true = {(0, 1)}
    pairs = {(0, 1), (0, 2), (1, 2)}
    counts, changes = compare(old, new, true, pairs)
    assert counts == {(True, "0", "kept"): 1, (False, "kept", "0"): 1, (False, "kept", "1"): 1}
    assert changes["before"] == 0 and changes["after"] == 1
    assert changes["tp_first"] + changes["fp_last"] == pytest.approx(changes["delta"])
    assert changes["fp_first"] + changes["tp_last"] == pytest.approx(changes["delta"])
    for invalid in (dict(new, status="method_error"), dict(new, alpha=.05), dict(new, edges=[])):
        with pytest.raises(ValueError):
            compare(old, invalid, true, pairs)
