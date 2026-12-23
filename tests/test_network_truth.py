import numpy as np

from extension.network_truth import Network, _truth, query_bank


def make_network(folder, *spec):
    for index, fields in enumerate(spec):
        (folder / f"{index:03d}.txt").write_text("\n".join(fields) + "\n")
    return Network(folder)


def test_gaussian_witness_uses_original_column_order(tmp_path):
    # In the fitted object's column order, a descendant precedes its parent.
    model = make_network(
        tmp_path,
        ("X", "continuous", "0", "2", "1", "0 2"),
        ("Y", "continuous", "0", "2", "1", "0 3"),
        ("U", "continuous", "0", "", "1", "0"),
    )
    assert np.isclose(model.partial_corr(0, 1, ()), 6 / np.sqrt(50))
    assert np.isclose(model.partial_corr(0, 1, (2,)), 0)
    assert _truth(model, (0, 1, (2,)))[0]
    assert model.ancestral_order(2)[0] == 2


def test_cpt_conditional_probability_residual(tmp_path):
    # Positive confounder probabilities and unequal conditional probabilities.
    model = make_network(
        tmp_path,
        ("U", "nominal", "2", "", "", ".5 .5"),
        ("X", "nominal", "2", "0", "", ".9 .1 .1 .9"),
        ("Y", "nominal", "2", "0", "", ".75 .25 .25 .75"),
    )
    assert np.isclose(model.discrete_effect(1, 2, ()), 0.1)
    assert np.isclose(model.discrete_effect(1, 2, (0,)), 0.0)
    assert _truth(model, (1, 2, (0,)))[0]


def test_mixed_moment_witness_conditions_on_discrete_and_continuous(tmp_path):
    # U and V are independent parents of X and Y. Both X and Y add U + 2V
    # to an independent unit Gaussian. Each conditioning set removes only one cause.
    model = make_network(
        tmp_path,
        ("X", "continuous", "0", "2 3", "1 1", "0 2 1 2"),
        ("Y", "continuous", "0", "2 3", "1 1", "0 2 1 2"),
        ("U", "nominal", "2", "", "", ".5 .5"),
        ("V", "continuous", "0", "", "1", "0"),
    )
    assert np.isclose(model.mixed_effect(0, 1, ()), 4.25 / 5.25)
    assert np.isclose(model.mixed_effect(0, 1, (2,)), 4 / 5)
    assert np.isclose(model.mixed_effect(0, 1, (3,)), 0.25 / 1.25)
    assert np.isclose(model.mixed_effect(0, 1, (2, 3)), 0)
    assert _truth(model, (0, 1, (2, 3)))[0]
    bank = query_bank(model)
    for order in {len(row["z"]) for row in bank}:
        labels = [row["is_null"] for row in bank if len(row["z"]) == order]
        assert len(labels) == 2 * sum(labels)
