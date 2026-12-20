# Type I error and power by input type

Each scenario uses 100 reference nulls, 160 evaluation nulls, and 80 alternative draws. The tables show native p-values at 5%. Rejection counts use completed calls. The last column counts completed evaluation calls out of all null and alternative attempts. The full table also gives power and Type I error after independent null calibration, with Wilson intervals and failure bounds. [Full metrics](metrics.csv) · [Frozen settings](../../../suites/typed-mixed-accuracy.json)

[Gaussian](#continuous-gaussian) · [Continuous and nominal](#continuous-and-nominal-endpoints) · [Continuous and ordinal](#continuous-and-ordinal-endpoints) · [Nominal pair](#nominal-endpoints) · [Continuous endpoints with mixed Z](#continuous-endpoints-with-mixed-conditioning)

## Continuous Gaussian

X, Y and both conditioning variables are continuous. At `n = 200, |Z| = 2`, the table uses native p-values at 5% for `correlation` (0.25).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| Fisher Z | 2.5% (4/160) | 95.0% (76/80) | 240/240 |
| Dense median-RBF KCI | 7.5% (12/160) | 82.5% (66/80) | 240/240 |
| GFCM | 8.1% (13/160) | 81.2% (65/80) | 240/240 |

## Continuous and nominal endpoints

X is continuous, Y has three nominal levels, and Z contains one continuous and one nominal covariate. The magnitude of the X residual changes the response probabilities. At `n = 160, |Z| = 2`, the table uses native p-values at 5% for `quadratic` (0.8).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| MXM MM | 3.8% (6/160) | 0.0% (0/80) | 240/240 |
| MRCIT | 4.4% (7/160) | 32.5% (26/80) | 240/240 |
| GFCM | 9.4% (15/160) | 66.2% (53/80) | 240/240 |
| Dense RBF × equality KCI | 11.2% (18/160) | 20.0% (16/80) | 240/240 |
| MixCIT §4.2 analytic reference | 16.9% (26/154) | 32.9% (26/79) | 233/240 |

### Rare categories in Z

The nominal conditioning probabilities are .90, .08 and .02. The comparison with the balanced setting also changes sample size. At `n = 256, |Z| = 2`, the table uses native p-values at 5% for `quadratic` (0.8).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| MXM MM | 4.4% (7/160) | 5.0% (4/80) | 240/240 |
| MRCIT | 3.8% (6/160) | 33.8% (27/80) | 240/240 |
| GFCM | 6.9% (11/160) | 93.8% (75/80) | 240/240 |
| Dense RBF × equality KCI | 5.6% (9/160) | 45.0% (36/80) | 240/240 |
| MixCIT §4.2 analytic reference | 13.2% (15/114) | 44.8% (26/58) | 172/240 |

## Continuous and ordinal endpoints

X is continuous, Y is ordinal, and Z contains one continuous and one nominal covariate. The alternative varies the scale of the latent response before thresholding. At `n = 240, |Z| = 2`, the table uses native p-values at 5% for `dispersion` (0.75).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| MXM MM | 5.6% (9/160) | 97.5% (78/80) | 240/240 |
| Tetrad basis-function LRT (order 2) | 3.8% (6/160) | 90.0% (72/80) | 240/240 |
| GFCM | 11.2% (18/160) | 93.8% (75/80) | 240/240 |
| Dense RBF × equality KCI | 8.1% (13/160) | 95.0% (76/80) | 240/240 |

## Nominal endpoints

X and Y each have three levels. Z mixes one continuous and one nominal covariate. X changes the category probabilities of Y under the alternative. At `n = 192, |Z| = 2`, the table uses native p-values at 5% for `categorical` (0.7).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| MXM MM | 4.4% (7/160) | 91.2% (73/80) | 240/240 |
| CMIknnMixed | 5.6% (9/160) | 31.2% (25/80) | 240/240 |
| GFCM | 8.1% (13/160) | 86.2% (69/80) | 240/240 |
| Dense RBF × equality KCI | 5.6% (9/160) | 75.0% (60/80) | 240/240 |

## Continuous endpoints with mixed conditioning

The sawtooth design has continuous endpoints and one continuous and one nominal conditioning variable. At `n = 1,000, |Z| = 2`, the table uses native p-values at 5% for `direct` (0.6).

| Configuration | Type I error | Power | Completed calls |
| --- | ---: | ---: | ---: |
| Tetrad DG-LRT | 4.4% (7/160) | 100.0% (80/80) | 240/240 |
| GFCM | 8.8% (14/160) | 100.0% (80/80) | 240/240 |
| Dense RBF × equality KCI | 6.9% (11/160) | 100.0% (80/80) | 240/240 |
| Tetrad FFCI | 100.0% (160/160) | 100.0% (80/80) | 240/240 |
| MRCIT | 100.0% (160/160) | 100.0% (80/80) | 240/240 |

The [mixed-data generator replays](../../mixed-replay/README.md) report the sawtooth factorial and its oracle calibration experiment alongside the released GFCM and Popescu generators. The [binary-strata comparison](../../extension-categorical/accuracy/README.md) covers dense and sparse categorical conditioning. The full typed table also includes its binary control.

[Paired differences](paired-differences.csv) · [Paired bootstrap intervals](paired-bootstrap.csv) · [Null calibration diagnostics](calibration.csv) · [Summary verification](../accuracy-verification.json) · [Input hash verification](../accuracy-splits.json) · [Typed comparison](../README.md)
