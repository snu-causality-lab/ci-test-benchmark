"""Synthetic paired draws for the HEALTHCARE class replacement comparison."""

import numpy as np
import pytest

from extension import healthcare_classes as hc


def study():
    spec = {"case": "toy", "panel": "mixed"}
    plan = dict(cases=[dict(id="toy")], panels={"mixed": ["a", "gfcm_author"]},
                seed=123, bootstrap=50, replicates=4, n=[100])
    # In the original bank A wins by specificity. Under oracle labels
    # GFCM wins by specificity. The two hybrid rules have different winners.
    original = np.array([[[1., .6], [.5, .8]]] * 4)
    oracle = np.array([[[.5, .6], [.9, .8]]] * 4)
    f1 = np.array([[.3, .6], [.8, .4]] * 2)
    return spec, plan, {100: (original, oracle, f1)}


def test_swapping_classes_separately_and_keeping_searches_paired():
    tables = hc.analyze(*study())
    choices = {(r["split"], r["rule"]): r for r in tables["choices"]}
    for split, gain in (("even_to_odd", -.4), ("odd_to_even", .3)):
        assert choices[split, "local_fixed"]["methods"] == choices[split, "oracle_alts"]["methods"] == "a"
        assert choices[split, "oracle_nulls"]["methods"] == choices[split, "oracle_fixed"]["methods"] == "gfcm_author"
        rows = {r["contrast"]: r for r in tables["contrasts"] if r["n"] == "all" and r["split"] == split}
        for key in ("oracle_nulls_minus_local_fixed", "oracle_fixed_minus_oracle_alts"):
            assert rows[key]["adj_f1"] == pytest.approx(gain)
            assert rows[key]["adj_f1_reselect_lo"] == pytest.approx(gain)
        assert rows["oracle_alts_minus_local_fixed"]["adj_f1"] == 0.
        assert rows["oracle_nulls_minus_typed_default"]["adj_f1"] == 0.


def test_equal_class_weights_ties_and_direction_of_the_split():
    spec, plan, draws = study()
    orig, oracle, _ = draws[100]
    # The even half ties on the hybrid, although the class counts differ.
    orig[::2, :, 1] = [.5, 1.]
    oracle[::2, :, 0] = [1., .5]
    orig[1::2, :, 1] = [.875, .125]
    oracle[1::2, :, 0] = [1., 0.]
    table = hc.analyze(spec, plan, draws)["choices"]
    rows = {r["split"]: r for r in table if r["rule"] == "oracle_nulls"}
    assert rows["even_to_odd"]["methods"] == "a|gfcm_author"
    assert rows["even_to_odd"]["training_score"] == .75
    assert rows["even_to_odd"]["adj_f1"] == pytest.approx(.6)
    assert rows["odd_to_even"]["methods"] == "a"
    assert rows["odd_to_even"]["adj_f1"] == .3


def test_reselection_uses_training_indices_and_reports_heldout_rejections():
    spec, plan, draws = study()
    _, oracle, _ = draws[100]
    oracle[0] = [[1., 1.], [0., 0.]]
    oracle[2] = [[0., 0.], [1., 1.]]
    result = hc.analyze(spec, plan, draws)
    row = next(r for r in result["contrasts"] if r["n"] == "all" and r["split"] == "even_to_odd"
               and r["contrast"] == "oracle_fixed_minus_typed_default")
    assert row["adj_f1_reselect_lo"] < row["adj_f1_lo"] < row["adj_f1_reselect_hi"]
    choice = next(r for r in result["choices"] if r["rule"] == "oracle_fixed" and r["split"] == "even_to_odd")
    assert choice["eval_oracle_null_rejection"] == pytest.approx(.30)


def test_error_rates_only_complement_specificity_for_complete_banks():
    assert hc.original_rates(dict(null_scheduled=8, null_valid=8, null_correct=6,
                                  alt_scheduled=8, alt_valid=8, alt_correct=5)) == (.75, .625)
    with pytest.raises(ValueError, match="incomplete"):
        hc.original_rates(dict(null_scheduled=8, null_valid=7, null_correct=6,
                               alt_scheduled=8, alt_valid=8, alt_correct=5))


def test_oracle_alternatives_can_reverse_the_choice_without_new_nulls():
    spec, plan, draws = study()
    _, oracle, _ = draws[100]
    oracle[:, :, 1] = [0., 1.]
    rows = {r["rule"]: r for r in hc.analyze(spec, plan, draws)["choices"] if r["split"] == "even_to_odd"}
    assert rows["local_fixed"]["methods"] == "a"
    assert rows["oracle_alts"]["methods"] == "gfcm_author"
    assert rows["oracle_alts"]["training_score"] == .75
