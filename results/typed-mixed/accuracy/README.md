# Type I error and power by input type

[Continuous Gaussian](#continuous-gaussian) · [Binary data](#binary-data) · [Continuous and nominal endpoints](#continuous-and-nominal-endpoints) · [Rare categories in Z](#rare-categories-in-z) · [Nominal endpoints](#nominal-endpoints) · [Continuous and ordinal endpoints](#continuous-and-ordinal-endpoints) · [Continuous endpoints with mixed conditioning](#continuous-endpoints-with-mixed-conditioning)

Each table lists every scheduled configuration in [design order](../../../suites/typed-mixed-accuracy.json). Compare Type I error against 5% before comparing power. The **oracle CRT** uses the true conditional distribution of X given Z.

Each rate shows rejections over completed calls. **Completed** counts evaluation calls across 160 null and 80 alternative draws. Bold counts flag missing answers. [Full results with Wilson intervals and bounds for missing answers](metrics.csv)

**Native** uses each test's own p-values. **Calibrated** uses the same evaluation draws after calibration on 100 independent reference nulls. A dash means the reference set was incomplete. In those rows the final column also gives the reference completion count.

## Continuous Gaussian

All four variables are continuous. Each draw has 200 observations and 2 conditioning variables. The alternative is `correlation` with strength 0.25.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 2.5%<br>4/160 | 95.0%<br>76/80 | 2.5%<br>4/160 | 95.0%<br>76/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 3.8%<br>6/160 | 95.0%<br>76/80 | 2.5%<br>4/160 | 95.0%<br>76/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 7.5%<br>12/160 | 88.8%<br>71/80 | 3.8%<br>6/160 | 80.0%<br>64/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 8.8%<br>14/160 | 83.8%<br>67/80 | 6.2%<br>10/160 | 81.2%<br>65/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 4.4%<br>7/160 | 81.2%<br>65/80 | 4.4%<br>7/160 | 81.2%<br>65/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 8.1%<br>13/160 | 81.2%<br>65/80 | 4.4%<br>7/160 | 71.2%<br>57/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 7.5%<br>12/160 | 82.5%<br>66/80 | 10.6%<br>17/160 | 87.5%<br>70/80 | 240/240 |
| [Fisher Z](../../../docs/ci-tests/fisher-z.md#fisher-z) | 2.5%<br>4/160 | 95.0%<br>76/80 | 2.5%<br>4/160 | 95.0%<br>76/80 | 240/240 |
| [Dense median KCI](../../../docs/ci-tests/kci.md#kci-rbf-median) | 7.5%<br>12/160 | 82.5%<br>66/80 | 10.6%<br>17/160 | 87.5%<br>70/80 | 240/240 |

## Binary data

All four variables are binary. The two covariates define four strata. Each draw has 320 observations and 2 conditioning variables. The alternative is `correlation` with strength 0.4.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 8.1%<br>13/160 | 100.0%<br>80/80 | 9.4%<br>15/160 | 100.0%<br>80/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 8.8%<br>14/160 | 100.0%<br>80/80 | 8.1%<br>13/160 | 100.0%<br>80/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 8.8%<br>14/160 | 100.0%<br>80/80 | 8.1%<br>13/160 | 100.0%<br>80/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 8.1%<br>13/160 | 95.0%<br>76/80 | 5.6%<br>9/160 | 92.5%<br>74/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 5.6%<br>9/160 | 92.5%<br>74/80 | 4.4%<br>7/160 | 92.5%<br>74/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 8.8%<br>14/160 | 100.0%<br>80/80 | 5.6%<br>9/160 | 100.0%<br>80/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 8.1%<br>13/160 | 91.2%<br>73/80 | 9.4%<br>15/160 | 91.2%<br>73/80 | 240/240 |
| [Asymptotic G²](../../../docs/ci-tests/g2.md#g2-stratified-asymptotic) | 8.1%<br>13/160 | 92.5%<br>74/80 | 4.4%<br>7/160 | 86.2%<br>69/80 | 240/240 |
| [Permutation G²](../../../docs/ci-tests/g2.md#g2-stratified-perm) | 6.2%<br>10/160 | 91.2%<br>73/80 | 5.6%<br>9/160 | 87.5%<br>70/80 | 240/240 |

## Continuous and nominal endpoints

X is continuous and Y has three levels. The magnitude of the X residual changes the response probabilities. Z contains one continuous and one nominal covariate. Each draw has 160 observations and 2 conditioning variables. The alternative is `quadratic` with strength 0.8.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 3.8%<br>6/160 | 0.0%<br>0/80 | 0.6%<br>1/160 | 0.0%<br>0/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 4.4%<br>7/160 | 1.2%<br>1/80 | 0.6%<br>1/160 | 0.0%<br>0/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 3.1%<br>5/160 | 18.8%<br>15/80 | 3.1%<br>5/160 | 23.8%<br>19/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 4.4%<br>7/160 | 32.5%<br>26/80 | 4.4%<br>7/160 | 31.2%<br>25/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 5.6%<br>9/160 | 21.2%<br>17/80 | 1.2%<br>2/160 | 17.5%<br>14/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 9.4%<br>15/160 | 66.2%<br>53/80 | 6.9%<br>11/160 | 62.5%<br>50/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 11.2%<br>18/160 | 20.0%<br>16/80 | 8.8%<br>14/160 | 12.5%<br>10/80 | 240/240 |
| [MixCIT analytic](../../../docs/ci-tests/mixcit.md#mixcit-analytic) | 16.9%<br>26/154 | 32.9%<br>26/79 | — | — | **233/240**<br>98/100 ref. |
| [Oracle CRT](../../../docs/ci-tests/crt.md#crt-oracle) | 5.6%<br>9/160 | 38.8%<br>31/80 | 1.9%<br>3/160 | 17.5%<br>14/80 | 240/240 |
| [CMIknnMixed](../../../docs/ci-tests/cmiknnmixed.md#cmiknn-mixed) | 1.9%<br>3/160 | 25.0%<br>20/80 | 1.9%<br>3/160 | 25.0%<br>20/80 | 240/240 |

### Rare categories in Z

The nominal covariate now has probabilities 0.90, 0.08 and 0.02. The sample size also changes. Each draw has 256 observations and 2 conditioning variables. The alternative is `quadratic` with strength 0.8.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 4.4%<br>7/160 | 5.0%<br>4/80 | 9.4%<br>15/160 | 10.0%<br>8/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 5.0%<br>8/160 | 8.8%<br>7/80 | 9.4%<br>15/160 | 10.0%<br>8/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 1.2%<br>2/160 | 47.5%<br>38/80 | 4.4%<br>7/160 | 62.5%<br>50/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 3.8%<br>6/160 | 33.8%<br>27/80 | 3.8%<br>6/160 | 33.8%<br>27/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 0.6%<br>1/160 | 56.2%<br>45/80 | 1.9%<br>3/160 | 60.0%<br>48/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 6.9%<br>11/160 | 93.8%<br>75/80 | 5.6%<br>9/160 | 93.8%<br>75/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 5.6%<br>9/160 | 45.0%<br>36/80 | 2.5%<br>4/160 | 40.0%<br>32/80 | 240/240 |
| [MixCIT analytic](../../../docs/ci-tests/mixcit.md#mixcit-analytic) | 13.2%<br>15/114 | 44.8%<br>26/58 | — | — | **172/240**<br>62/100 ref. |
| [Oracle CRT](../../../docs/ci-tests/crt.md#crt-oracle) | 5.6%<br>9/160 | 31.2%<br>25/80 | 12.5%<br>20/160 | 45.0%<br>36/80 | 240/240 |

## Nominal endpoints

X and Y each have three levels. X changes the response probabilities of Y. Z contains one continuous and one nominal covariate. Each draw has 192 observations and 2 conditioning variables. The alternative is `categorical` with strength 0.7.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 4.4%<br>7/160 | 91.2%<br>73/80 | 2.5%<br>4/160 | 90.0%<br>72/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 3.1%<br>5/160 | 83.8%<br>67/80 | 3.1%<br>5/160 | 83.8%<br>67/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 3.1%<br>5/160 | 82.5%<br>66/80 | 3.1%<br>5/160 | 83.8%<br>67/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 5.6%<br>9/160 | 82.5%<br>66/80 | 1.9%<br>3/160 | 73.8%<br>59/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 5.6%<br>9/160 | 91.2%<br>73/80 | 3.8%<br>6/160 | 90.0%<br>72/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 8.1%<br>13/160 | 86.2%<br>69/80 | 6.9%<br>11/160 | 83.8%<br>67/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 5.6%<br>9/160 | 75.0%<br>60/80 | 3.1%<br>5/160 | 71.2%<br>57/80 | 240/240 |
| [MixCIT analytic](../../../docs/ci-tests/mixcit.md#mixcit-analytic) | 11.9%<br>18/151 | 34.6%<br>27/78 | — | — | **229/240**<br>95/100 ref. |
| [Oracle CRT](../../../docs/ci-tests/crt.md#crt-oracle) | 1.9%<br>3/160 | 31.2%<br>25/80 | 1.9%<br>3/160 | 30.0%<br>24/80 | 240/240 |
| [CMIknnMixed](../../../docs/ci-tests/cmiknnmixed.md#cmiknn-mixed) | 5.6%<br>9/160 | 31.2%<br>25/80 | 5.0%<br>8/160 | 28.7%<br>23/80 | 240/240 |

## Continuous and ordinal endpoints

X is continuous and Y is ordinal. The alternative changes the scale of the latent response before thresholding. Z contains one continuous and one nominal covariate. Each draw has 240 observations and 2 conditioning variables. The alternative is `dispersion` with strength 0.75.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 5.6%<br>9/160 | 97.5%<br>78/80 | 8.8%<br>14/160 | 98.8%<br>79/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 5.0%<br>8/160 | 96.2%<br>77/80 | 7.5%<br>12/160 | 97.5%<br>78/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 3.8%<br>6/160 | 90.0%<br>72/80 | 10.6%<br>17/160 | 96.2%<br>77/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 6.2%<br>10/160 | 82.5%<br>66/80 | 5.6%<br>9/160 | 81.2%<br>65/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 6.9%<br>11/160 | 98.8%<br>79/80 | 6.2%<br>10/160 | 98.8%<br>79/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 11.2%<br>18/160 | 93.8%<br>75/80 | 10.6%<br>17/160 | 93.8%<br>75/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 8.1%<br>13/160 | 95.0%<br>76/80 | 8.8%<br>14/160 | 96.2%<br>77/80 | 240/240 |
| [MixCIT analytic](../../../docs/ci-tests/mixcit.md#mixcit-analytic) | 13.2%<br>20/151 | 46.2%<br>36/78 | — | — | **229/240**<br>94/100 ref. |
| [Oracle CRT](../../../docs/ci-tests/crt.md#crt-oracle) | 3.1%<br>5/160 | 73.8%<br>59/80 | 3.1%<br>5/160 | 66.2%<br>53/80 | 240/240 |

## Continuous endpoints with mixed conditioning

The sawtooth design has continuous endpoints and one continuous and one nominal covariate. Each draw has 1,000 observations and 2 conditioning variables. The alternative is `direct` with strength 0.6.

| Configuration | Native Type I | Native power | Calibrated Type I | Calibrated power | Completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| [MXM MM](../../../docs/ci-tests/mxm.md#mxm-mm) | 3.8%<br>6/160 | 100.0%<br>80/80 | 3.8%<br>6/160 | 100.0%<br>80/80 | 240/240 |
| [DG LRT](../../../docs/ci-tests/dg-lrt.md#dg-lrt-tetrad) | 4.4%<br>7/160 | 100.0%<br>80/80 | 3.8%<br>6/160 | 100.0%<br>80/80 | 240/240 |
| [Basis LRT (order 2)](../../../docs/ci-tests/bf-lrt.md#bf-lrt-tetrad) | 37.5%<br>60/160 | 100.0%<br>80/80 | 5.0%<br>8/160 | 100.0%<br>80/80 | 240/240 |
| [MRCIT](../../../docs/ci-tests/mrcit.md#mrcit-author) | 100.0%<br>160/160 | 100.0%<br>80/80 | 0.0%<br>0/160 | 0.0%<br>0/80 | 240/240 |
| [FFCI](../../../docs/ci-tests/ffci.md#ffci-tetrad) | 100.0%<br>160/160 | 100.0%<br>80/80 | 0.0%<br>0/160 | 0.0%<br>0/80 | 240/240 |
| [GFCM](../../../docs/ci-tests/gfcm.md#gfcm-author) | 8.8%<br>14/160 | 100.0%<br>80/80 | 10.6%<br>17/160 | 100.0%<br>80/80 | 240/240 |
| [RBF × equality KCI](../../../docs/ci-tests/kci.md#kci-rbf-delta) | 6.9%<br>11/160 | 100.0%<br>80/80 | 13.1%<br>21/160 | 100.0%<br>80/80 | 240/240 |
| [MixCIT analytic](../../../docs/ci-tests/mixcit.md#mixcit-analytic) | 0.0%<br>0/160 | 97.5%<br>78/80 | 5.6%<br>9/160 | 100.0%<br>80/80 | 240/240 |
| [Oracle CRT](../../../docs/ci-tests/crt.md#crt-oracle) | 4.4%<br>7/160 | 98.8%<br>79/80 | 3.1%<br>5/160 | 96.2%<br>77/80 | 240/240 |

## Interpretation and reproduction

The [mixed-data replays](../../mixed-replay/README.md) examine the sawtooth design and its oracle calibration experiment. The [binary-strata comparison](../../extension-categorical/accuracy/README.md) covers dense and sparse conditioning strata.

[Paired differences](paired-differences.csv) · [Paired bootstrap intervals](paired-bootstrap.csv) · [Null calibration diagnostics](calibration.csv) · [Summary verification](../accuracy-verification.json) · [Input hash verification](../accuracy-splits.json) · [Typed comparison](../README.md)

Run `python -m extension.typed_tables --check` from the repository root to verify this page against the frozen schedule and results.
