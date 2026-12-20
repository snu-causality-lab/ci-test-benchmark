# Continuous tests for nonlinear association

The comparisons below use a cutoff from independent reference nulls. Type I error comes from separate evaluation nulls. Rejection counts use completed calls, and completion covers the null and displayed alternatives. [Full metrics and Wilson intervals](metrics.csv) · [Frozen settings](../../../suites/extension-frozen.json)

## Continuous sign-changing association

The Gaussian-copula alternative changes the sign of conditional residual correlation across Z. At `n = 144, |Z| = 2`, the table uses independent null calibration at 5% for `sign_switch` (0.58).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| Fisher Z | 3.1% (5/160) | 8.8% (7/80) | 240/240 |
| causal-learn RBF KCI | 4.4% (7/160) | 78.8% (63/80) | 240/240 |
| FastKCI | 6.2% (10/160) | 12.5% (10/80) | 240/240 |
| RCoT | 2.5% (4/160) | 57.5% (46/80) | 240/240 |

## Continuous tail dependence

The alternatives associate residual magnitudes while keeping conditional covariance zero. At `n = 192, |Z| = 3`, the table uses independent null calibration at 5% for `tail_agreement` (0.72) and `tail_switch` (0.76).

| Configuration | Type I error | Power (tail agreement) | Power (tail switch) | Completed calls |
| --- | ---: | ---: | ---: | ---: |
| GCM with kernel ridge | 5.0% (8/160) | 2.5% (2/80) | 2.5% (2/80) | 320/320 |
| causal-learn RBF KCI | 6.2% (10/160) | 0.0% (0/80) | 3.8% (3/80) | 320/320 |
| RCoT | 6.9% (11/160) | 5.0% (4/80) | 2.5% (2/80) | 320/320 |
| CMIknn | 3.1% (5/160) | 8.8% (7/80) | 1.2% (1/80) | 320/320 |

The full metrics include the directional copula alternative, continuous–binary endpoints and other configurations. For dense or sparse binary strata, see the [categorical replay](../../extension-categorical/accuracy/README.md), which supplies the corrected permutation G² values.

[Calibration diagnostics](calibration.csv) · [Paired differences](paired-differences.csv) · [Paired bootstrap intervals](paired-bootstrap.csv) · [Frontier eligibility and estimates](frontier.csv) · [Extension accuracy](../README.md)
