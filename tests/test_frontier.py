import json

import pytest

from ci_benchmark.frontier import summarize_frontier


def metric_pair(
    method,
    *,
    null_rejected=2,
    alt_rejected=60,
    alt_completed=100,
    wall=1.0,
    rss=10.0,
    mode="cold_worker",
):
    common = {
        "case": "population-a",
        "method": method,
        "calibration": "nominal",
        "alpha": 0.05,
        "attempted": 100,
        "execution_mode": mode,
        "p50_wall_s": wall,
        "p95_wall_s": 1.5 * wall,
        "p50_peak_rss_mib": rss,
        "p95_peak_rss_mib": 2 * rss if rss is not None else None,
    }
    null = dict(
        common,
        split="null",
        alternative="null",
        strength=0,
        completed=100,
        rejected=null_rejected,
        statuses=json.dumps({"ok": 100}),
    )
    statuses = {"ok": alt_completed}
    if alt_completed != 100:
        statuses["timeout"] = 100 - alt_completed
    alt = dict(
        common,
        split="alternative",
        alternative="shared_noise",
        strength=0.4,
        completed=alt_completed,
        rejected=alt_rejected,
        statuses=json.dumps(statuses),
    )
    return null, alt


def test_frontier_uses_nominal_wilson_and_counts_failures():
    rows = [
        *metric_pair("fisher_z", wall=1, rss=200),
        *metric_pair("gcm_linear", wall=2, rss=100),
        *metric_pair("gcm_krr", wall=0.1, rss=3, alt_rejected=95, null_rejected=5),
        *metric_pair("rcot_causal_learn", alt_rejected=95, alt_completed=99),
        *metric_pair("kci_rbf_median", wall=3, rss=300, alt_rejected=55),
        *metric_pair("crt_oracle", wall=0.001, rss=1, alt_rejected=100),
    ]
    rows.append(dict(rows[1], calibration="matched", rejected=0))
    result = {row["method"]: row for row in summarize_frontier(rows)}
    assert "crt_oracle" not in result
    assert result["fisher_z"]["power"] == 0.6
    assert result["fisher_z"]["non_dominated"] is True
    assert result["gcm_linear"]["non_dominated"] is True
    assert result["kci_rbf_median"]["non_dominated"] is False

    screened = result["gcm_krr"]
    assert screened["type_i"] == 0.05
    assert screened["null_pointwise_wilson95_high"] > 0.10
    assert screened["ineligibility_reasons"] == "size_bound_exceeds_tolerance"
    failed = result["rcot_causal_learn"]
    assert failed["ineligibility_reasons"] == "incomplete_alternative"
    assert failed["alternative_failures"] == 1
    assert failed["alternative_attempted"] == 100
    assert failed["alternative_all_attempts_high"] == 0.96


def test_frontier_compares_only_costs_available_under_the_same_mode():
    misaligned_null, misaligned_alt = metric_pair("kci_rbf_median", rss=None)
    misaligned_alt["execution_mode"] = "reusable_worker"
    rows = [
        *metric_pair("fisher_z", mode="reusable_worker", rss=None),
        *metric_pair("gcm_linear", mode="reusable_worker", wall=2, rss=1),
        *metric_pair("gcm_krr", mode="cold_worker", wall=0.01, rss=1),
        misaligned_null,
        misaligned_alt,
    ]
    result = {row["method"]: row for row in summarize_frontier(rows)}
    warm = result["fisher_z"]
    assert warm["non_dominated"] is True
    assert warm["frontier_comparable_methods"] == 2
    assert (
        warm["frontier_objectives"]
        == "power|alternative_p50_wall_s|alternative_p95_wall_s"
    )
    assert "alternative_p95_peak_rss_mib" in warm["frontier_missing_common_costs"]
    assert warm["alternative_p95_peak_rss_mib"] is None
    assert result["gcm_linear"]["non_dominated"] is False
    assert result["gcm_krr"]["frontier_comparable_methods"] == 1
    assert result["kci_rbf_median"]["non_dominated"] is None


def test_frontier_rejects_an_unpaired_summary():
    with pytest.raises(ValueError, match="null and alternative methods disagree"):
        summarize_frontier([*metric_pair("fisher_z"), metric_pair("gcm_linear")[0]])
