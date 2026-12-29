# Kernel ridge GCM under opposite directions of dependence

**The same method led in both directions** in the curved model with two covariates, among the four configurations that rejected at most 7.5% of the evaluation nulls using their own p-values. Kernel ridge GCM had the highest observed power, followed by median-RBF KCI, RCoT and empirical-width KCI. The order also held after rank calibration. The [reversal between Fisher Z and empirical-width KCI](../README.md) involved a method that rejected 44.2% of these nulls.

[All 80 paired comparisons](pairs.csv) · [Underlying rates and counts](../rates.csv) · [Direction study](../README.md) · [Reproduce](../../../docs/diagnostics-replay.md)

## Curved means, 256 observations and two covariates

Kernel ridge GCM rejected 203 of 240 positive alternatives (84.6%) and 191 of 240 negative alternatives (79.6%). After calibration, the counts were 196 (81.7%) and 179 (74.6%). Each row gives **kernel ridge GCM minus the named method** in percentage points with a paired 95% interval.

| Comparator | Innovation correlation | Native power difference | Rank-calibrated power difference |
| --- | ---: | ---: | ---: |
| Median-RBF KCI | +3/16 | +19.17 [13.75, 25.00] | +28.33 [12.08, 37.50] |
| Median-RBF KCI | −3/16 | +11.25 [5.83, 17.08] | +22.92 [4.58, 31.25] |
| RCoT | +3/16 | +24.58 [18.33, 30.83] | +38.33 [20.83, 49.17] |
| RCoT | −3/16 | +20.42 [14.17, 27.08] | +30.00 [15.41, 44.58] |
| Empirical-width KCI (causal-learn) | +3/16 | +29.58 [22.92, 36.25] | +42.92 [22.92, 52.50] |
| Empirical-width KCI (causal-learn) | −3/16 | +24.58 [17.50, 30.83] | +34.17 [15.42, 45.00] |

For example, at −3/16 the native tests disagreed on 47 draws. Kernel ridge GCM alone rejected 37 and median-RBF KCI alone rejected 10. The difference was 27/240, or 11.25 points. Their native null rejection rates also differed, at 5.4% and 2.9%, respectively.

## How far does the result carry?

The 7.5% cutoff describes an observed subset chosen after seeing the results. With only 240 evaluation nulls, kernel ridge GCM's 13 rejections give a Wilson 95% interval of 3.19–9.05%. The data leave room for a true rate above the cutoff. Rank calibration uses 240 additional reference nulls per setting. The four methods' calibrated null rejection rates ranged from 1.7% to 3.3%.

At **20 covariates** in the curved model, all six native null rates exceeded 7.5%. After calibration, kernel ridge GCM minus empirical-width KCI was +29.58 points [17.08, 45.42] at +3/16 and −10.00 [−17.50, −1.25] at −3/16. Their calibrated null rates were 2.9% and 2.1%. The two-covariate ordering depends on the setting. Both alternatives test correlated innovations, which suit a residual covariance test.

## Data and uncertainty

The [analysis](../../../extension/direction_pairs.py) reuses the redacted `directions/` shards from the [v2.4.0 archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.4.0/ci-robustness-v2.4.0.tar.gz). It checks the shard hashes, all 144 published rate rows and the 16 earlier comparisons with Fisher Z. The [full table](pairs.csv) includes all five comparators, both directions and eight settings without filtering.

Intervals are pointwise percentiles from 2,000 bootstrap samples. We resampled reference nulls separately from evaluation draws and kept the indices paired across methods and directions. The intervals account for variation in the estimated rank cutoff. They do not adjust for multiple comparisons or the retrospective choice of subset.
