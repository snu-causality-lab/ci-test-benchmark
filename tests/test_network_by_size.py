"""Small cases for alternative tied choices and paired held-out comparisons."""

import numpy as np
import pytest

from extension import network_by_size as ns


def test_omissions_apply_to_evaluation_targets_and_sizes():
    for case in ("mehra", "sangiovese"):
        for n in (100, 250):
            groups = ns.scopes(case, "mixed", n)
            assert "four" in groups and "other_41" not in groups and "mixed_four" not in groups
            assert f"mixed_n{n}" in groups and f"n{n}" in groups
        groups = ns.scopes(case, "mixed", 500)
        assert {"other_41", "other_36", "n_ge_500", "mixed_n_ge_500"} <= set(groups)
    groups = ns.scopes("healthcare", "mixed", 100)
    assert "other_41" in groups and "other_36" not in groups
    assert "four" not in ns.scopes("alarm", "categorical", 250)


def test_changing_mixed_candidate_preserves_other_panel_defaults():
    f1 = np.array([[.3, .9], [.4, .6]])
    mixed = ["gfcm_author", "mxm_mm"]
    result = ns.baselines("continuous", ["fisher_z", "gcm_krr"], f1, mixed)
    for x in result.values():
        np.testing.assert_array_equal(x, f1[:, 0])
    result = ns.baselines("mixed", mixed, f1, mixed)
    np.testing.assert_array_equal(result["mxm_mm"], f1[:, 1])


def test_contrasts_average_paired_cells_before_taking_intervals():
    x = np.array([[.8, .5, 1.], [.4, 1., .5]])
    y = np.array([[.2, .2, .5], [.6, .5, .2]])
    row = ns.contrast(x, y)
    assert row["difference"] == pytest.approx(.2)
    assert row["p025"] == pytest.approx(.4)
    assert row["p975"] == pytest.approx(.4)
    assert (row["higher"], row["tied"], row["lower"]) == (1, 0, 1)


def test_selection_is_repeated_on_the_other_two_peers():
    panel = ["gfcm_author", "mxm_mm"]
    panels = dict(mixed=panel)
    kinds = {"healthcare": "mixed", "mehra": "mixed", "sangiovese": "mixed"}
    b = np.array([[.5, .5], [.8, .2]])
    evaluation = np.array([[.9, .1], [.8, .2]])
    pilot = np.array([[.2, .9], [.9, .1]])
    scores = {(case, 100, 0): dict(balanced=b, adj_f1=pilot) for case in kinds}
    scores["healthcare", 100, 0] = dict(balanced=b, adj_f1=evaluation)
    scores["healthcare", 100, 1] = dict(balanced=b, adj_f1=evaluation)
    choices, fixed = ns.cell(scores, kinds, panels, "healthcare", 100, 0)
    assert choices["pilot"][0] == "mxm_mm"
    np.testing.assert_array_equal(choices["pilot"][1], [.1, .8])
    np.testing.assert_array_equal(fixed["mxm_mm"], [.1, .2])
    np.testing.assert_array_equal(choices["local_fixed"][1], [.5, .8])
