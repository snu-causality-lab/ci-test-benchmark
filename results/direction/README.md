# How the direction of dependence changes power

**Kernel ridge GCM had the highest observed native power in both directions among the four configurations with native null rejection at or below 7.5% in the table below.** They kept the same order after rank calibration. The cutoff is a retrospective descriptive filter on 240 nulls. Correlated innovations favor procedures that detect residual covariance. [Paired comparisons against kernel ridge GCM](pairs/README.md)

One specific comparison reversed. With curved conditional means and two covariates, rank-calibrated Fisher Z rejected 148 of 240 positive alternatives and 0 of 240 negative alternatives. Empirical-width KCI rejected 93 and 97. Fisher Z's native null rejection rate was 44.2% in this design.

[All rates and intervals](rates.csv) · [Paired differences](contrasts.csv) · [Time and memory](resources.csv) · [Analysis plan](../../docs/direction-plan.md) · [Reproduce](../../docs/robustness-replay.md)

## Curved means with two covariates

Each entry is a rejection percentage over 240 draws at a nominal 5% threshold. The positive and negative alternatives have innovation correlations +3/16 and −3/16. Within a pair we kept the covariates, conditional means, two underlying noise vectors and method seeds fixed.

| Configuration | Native null | Native + | Native − | Calibrated null | Calibrated + | Calibrated − |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fisher Z | 44.2 | 95.8 | 9.2 | 2.5 | 61.7 | 0.0 |
| OLS GCM | 39.6 | 95.4 | 8.8 | 2.9 | 61.7 | 0.0 |
| Kernel ridge GCM | 5.4 | 84.6 | 79.6 | 3.3 | 81.7 | 74.6 |
| RCoT | 7.1 | 60.0 | 59.2 | 3.3 | 43.3 | 44.6 |
| Median-RBF KCI | 2.9 | 65.4 | 68.3 | 1.7 | 53.3 | 51.7 |
| Empirical-width KCI (causal-learn) | 5.8 | 55.0 | 55.0 | 2.1 | 38.8 | 40.4 |

The paired difference in calibrated power, empirical-width KCI minus Fisher Z, was **−22.92 percentage points** [−40.83, −4.99] for positive correlation and **+40.42** [31.25, 58.33] for negative correlation. The two methods rejected 5 and 6 of 240 evaluation nulls after calibration. With their own p-values, Fisher Z rejected 106 nulls and KCI rejected 14. Comparing native power alone would overlook this difference in Type I error.

## Why calibration leaves a direction effect

In the [curved model](../../docs/evaluation-plan-v2.md), both conditional means contain 0.4AB, where A and B are independent standard normal covariates. Linear adjustment leaves this interaction in both residuals. It contributes 0.16 to their population covariance, so the residual covariance is 0.16 under the CI null, 0.3475 under the positive alternative and −0.0275 under the negative alternative. The negative alternative therefore brings the partial correlation closer to zero. Calibrating the cutoff under the null still leaves Fisher Z looking for large absolute partial correlations.

The size of this effect depends on the design and the test. In the linear model with two covariates, the calibrated Fisher Z difference between positive and negative alternatives was −0.83 points [−8.75, 8.33]. In the curved model it was +61.67 [50.00, 77.50].

For kernel ridge GCM in the curved model, the calibrated positive-minus-negative difference was +7.08 points [−2.92, 14.58] with two covariates and +43.33 [29.58, 62.08] with 100. At 100 covariates, its null rejection was 36.7% before calibration and 1.7% after calibration. A common nominal threshold still permits different attained sizes.

## Scope and checks

This retrospective analysis covers eight settings with 256 observations and 2, 20, 50 or 100 covariates. The dimensions share endpoints within each design. We retained all settings. Each method used the same 240 independent reference nulls for both directions, counting ties conservatively. Intervals for differences are pointwise 95% percentile intervals from 2,000 paired bootstrap samples. We resampled reference and evaluation draws separately. Zero observed rejections do not establish zero population power.

All 46,080 calls completed. The [run record](summary.json) checks 96 published rows. An [additional comparison](historical.json) found exact agreement with 28,800 archived [challenge](../challenge-v2/README.md) p-values and 5,760 archived [KCI comparison](../kci-dimension/README.md) p-values. Only the negative alternatives extend the original data. The [independent check](independent.json) recomputes the rates and paired intervals by counting inclusive ranks in the resampled reference sets.
