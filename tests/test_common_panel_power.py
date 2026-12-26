from extension.common_panel_power import Condition, Trial, analyze_panel, eligibility, family_reference


def small_panel(conditions, trial_rates):
    methods = ("first", "second", "third")
    owners = {"first": "one", "second": "two", "third": "three"}
    nulls, alts = {}, {}
    for condition, rates in zip(conditions, trial_rates, strict=True):
        for method, rate in zip(methods, rates, strict=True):
            nulls[(condition.suite, condition.case, condition.n, method)] = Trial(100, 100, .05)
            alts[(*condition.key, method)] = Trial(100, 100, rate)
    return methods, owners, nulls, alts


def test_eligibility_rejects_incomplete_and_out_of_band_results():
    assert not eligibility(Trial(10, 10, .025), Trial(10, 10, 0.), (.025, .075))
    assert eligibility(Trial(10, 10, .08), Trial(10, 9, .3), (.025, .075)) == [
        "incomplete_alt", "attained_size_outside_band"
    ]


def test_matched_panel_credits_each_population_equally_and_preserves_support():
    ids = ("first", "second", "third")
    conditions = [
        Condition("Typed", "case-one", 100, "direct", .5, "one", ids),
        Condition("Typed", "case-one", 100, "tail", .5, "one", ids),
        Condition("Typed", "case-two", 100, "direct", .5, "two", ids),
        Condition("Typed", "case-three", 100, "direct", .5, "three", ids),
        Condition("Typed", "case-four", 100, "direct", .5, "four", ids[:2]),
    ]
    rates = [(0., .6, .7), (0., .6, .7), (1., .6, .7), (.99, .99, .99), (.01, .01, .01)]
    methods, owners, nulls, alts = small_panel(conditions, rates)
    alts[(*conditions[3].key, "second")] = Trial(100, 99, .99)
    counts, support, cells, results = analyze_panel(
        {"id": "test", "input_type": "Mixed"}, methods, conditions, owners,
        (nulls, alts), (.025, .075)
    )
    assert counts["in_scope_conditions"] == 5
    assert counts["jointly_scheduled_conditions"] == 4
    assert counts["retained_conditions"] == 3
    assert counts["retained_populations"] == 2
    assert [row["status"] for row in support] == [
        "retained", "retained", "retained", "excluded", "unscheduled"
    ]
    assert support[3]["ineligible_methods"] == "second"
    assert support[4]["unscheduled_methods"] == "third"
    assert all(row["retained"] is False for row in cells if row["case"] == "case-three")
    assert results[0]["mean_power_equal_population"] == .5
    assert results[0]["median_power_by_condition"] == 0.
    assert results[0]["common_panel_rating"] == "Variable"


def test_variants_share_one_family_in_the_reference():
    powers = {"first": .7, "second": .8, "third": .9}
    owners = {"first": "same", "second": "same", "third": "other"}
    assert family_reference(powers, owners, min_families=3) is None
    assert family_reference(powers, owners, min_families=1) == .825
