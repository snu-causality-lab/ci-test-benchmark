# Categorical tests in dense and sparse strata

Compare native p-values at 5% on the frozen binary cases. This replay supplies the corrected permutation G² results. The other configurations use the same evaluation datasets. Rejection counts use completed calls, and completion includes the null and alternative draws. [Full metrics and Wilson intervals](metrics.csv) · [Frozen settings](../../../suites/extension-frozen.json)

## Dense binary strata

Both endpoints and both conditioning variables are binary. At `n = 320, |Z| = 2`, the table uses native p-values at 5% for `correlation` (0.4).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| Stratified asymptotic G² | 4.4% (7/160) | 96.2% (77/80) | 240/240 |
| Stratified permutation G² | 2.5% (4/160) | 95.0% (76/80) | 240/240 |
| wUCI | 3.1% (5/160) | 96.2% (77/80) | 240/240 |

## Sparse binary strata

The same sample size is spread across strata defined by seven binary conditioners. At `n = 320, |Z| = 7`, the table uses native p-values at 5% for `correlation` (0.4).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| Stratified asymptotic G² | 99.4% (159/160) | 100.0% (80/80) | 240/240 |
| Stratified permutation G² | 5.6% (9/160) | 30.0% (24/80) | 240/240 |
| wUCI | 6.2% (10/160) | 11.2% (9/80) | 240/240 |

[Correction on the original inputs](../accuracy-verified.json) · [Calibration diagnostics](calibration.csv) · [Paired differences](paired-differences.csv) · [Paired bootstrap intervals](paired-bootstrap.csv) · [Interval verification](../categorical-intervals.json) · [Categorical results](../README.md)
