"""Exercise isolated reference cutoffs, strict graph decisions and pairing."""

from types import SimpleNamespace

import numpy as np
import pytest

from extension import calibrate_networks as calibration
from extension.mehra_cutoffs import fixed_rates, paired_results, replay_trace


def test_strict_boundary_uses_only_even_nulls_and_counts_heldout_ties():
    rows = [dict(null_p=[.01, .05, .50], alt_p=[0.]), dict(null_p=[.05, .50, .01], alt_p=[.02, .05])]
    reference = calibration.Boundary(.05, .5, 1, 1)
    published = dict(cutoff=.05, tie_fraction=.5, reference_below_cutoff=1, reference_at_cutoff=1,
                     reference_null_scheduled=3, reference_null_valid=3)
    for label, key in (("type_i", "null_p"), ("power", "alt_p")):
        published.update(calibration.describe(label, calibration.evaluate(rows[1][key], .5, reference)))
    result = fixed_rates({"method": "toy"}, rows, 0, .5, published)
    assert result["heldout_type_i_ties"] == result["heldout_power_ties"] == 1
    assert result["calibrated_type_i_rejections"] == result["calibrated_power_rejections"] == 1.5
    assert result["strict_type_i_rejections"] == result["strict_power_rejections"] == 1


def test_exact_boundary_keeps_no_edge_in_a_two_node_search():
    draw = SimpleNamespace(constant=[False, False])
    result = dict(status="ok", edges=[], answers=[(0, 1, (), .2)], requests=1)
    assert replay_trace(result, draw, {"search_nodes": [0, 1]}, .2, 0) == 1
    with pytest.raises(ValueError, match="did not replay"):
        replay_trace(dict(result, edges=[(0, 1)]), draw, {"search_nodes": [0, 1]}, .2, 0)


def test_change_in_gap_uses_the_same_draws_for_both_methods_and_cutoffs():
    def rows(values):
        return [dict(rep=rep, adj_f1=value, oracle_f1=value, precision=value, recall=value, search_success=True)
                for rep, value in enumerate(values)]

    native = {"fixed": rows([.4, .2]), "pilot": rows([.6, .4])}
    calibrated = {"fixed": rows([.4, .1]), "pilot": rows([.5, .2])}
    _, contrasts = paired_results({}, list(native), native, calibrated, np.array([[0, 0], [1, 1]]))
    change = {r["contrast"]: r for r in contrasts}["calibrated_minus_native_gap"]
    assert change["adj_f1"] == pytest.approx(-.1)
    assert change["adj_f1_lo"] == change["adj_f1_hi"] == pytest.approx(-.1)
