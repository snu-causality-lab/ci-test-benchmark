# Calibrated power on common conditions

Method-page ratings can use different sets of alternatives. This analysis fixes the candidate roster and uses the same conditions for every test in each panel. The original calibration rules retained **38 of 45** external conditions with fractional rejection at the boundary and **8 of 19** standalone conditions with inclusive ranks. [Panel coverage](coverage.csv) · [Power by panel and method](power.csv)

The current guide uses inclusive ranks on both sets of data. The [updated network comparison](../networks/rank-calibration/README.md) retains **36 of 45** external conditions. The standalone results here still apply. [See all complete panels alongside the screened panels](../size-selection/README.md#which-comparisons-survive).

| Panel | Candidates | Jointly scheduled conditions | Retained conditions | Retained network or generator groups |
| --- | ---: | ---: | ---: | ---: |
| External continuous | 4 | 15 | 15 | 3 |
| External categorical | 5 | 15 | 10 | 3 |
| External mixed | 5 | 15 | 13 | 3 |
| Standalone continuous | 4 | 10 | 6 | 2 |
| Standalone categorical | 3 | 2 | 1 | 1 |
| Standalone mixed, typed scenarios | 5 | 5 | 1 | 1 |
| Standalone continuous–binary | 5 | 2 | 0 | 0 |

Under the original rule, restricting the comparison to shared conditions preserved all 14 configuration-by-panel power labels on the external networks. The standalone continuous configurations remained Variable, with six shared conditions. The typed mixed panel retained only the nominal–nominal alternative at n = 192. That single condition is below the guide's two-comparison minimum for a power label. [Retained and excluded conditions](conditions.csv)

In the continuous–binary example, CIml's original power estimates were 65% on the graded alternative and 5% on the symmetric one. On the same two conditions, CMIknnMixed had 9.38% attained calibrated Type I error, above the 7.5% eligibility limit. The complete five-candidate panel therefore has no retained conditions. The two original CIml estimates remain available as results for that design. [CIml profile](../../docs/ci-tests/ciml.md) · [Condition-level rates and exclusion reasons](method_cells.csv)

## Design and interpretation

The three external panels use the original candidate rosters. The standalone rosters use benchmarks that share relevant baselines, with a separate continuous–binary panel for the CIml example. The [manifest](../../suites/common-panel-power.json) fixes the panels, their source suites, and the input hashes. A condition is one suite, case, sample size, alternative, and strength. External networks use each fitted network and sample size's fixed query bank as one condition. Joint scheduling is determined by the original manifests. Common eligibility requires every candidate to complete the null and alternative runs and attain calibrated Type I error between 2.5% and 7.5%. The band allows different attained rates within that range.

The summary averages power within each retained network or generator group first, then weights those groups equally. Displayed power labels keep the original thresholds and condition-level weighting. Within each condition the reference is the median across method families. Each family contributes the median of its configurations. The [power table](power.csv) shows the original guide labels restricted to jointly scheduled conditions, labels using eligible members of the fixed roster, and labels using the common conditions. The categorical standalone panel contains two method families and therefore uses raw power without graded labels.

The analysis is conditional on the chosen candidate sets, reference-null simulations, and retained conditions. An excluded condition can reflect a noisy reference cutoff or evaluation sample, even with perfectly uniform p-values. With 100 reference and 160 evaluation nulls, the chance of missing this band is 29.32% under independent continuous draws. All 19 jointly scheduled standalone conditions had complete results. [Power and coverage with and without the screen](../size-selection/README.md#which-comparisons-survive) · [Calculation and assumptions](../size-selection/README.md#how-often-can-the-screen-exclude-a-valid-test) No CI tests were rerun. [Input and output hashes](summary.json) · [Reproduce](../../docs/reproduction.md#compare-calibrated-power-on-common-conditions)
