# What drove FFCI’s null rejections on GFCM CC?

At nominal 5%, the default [Fourier Feature Conditional Independence test (FFCI)](https://arxiv.org/abs/2605.05743) rejected all 500 fresh null datasets. **Allowing stratum-specific slopes and reducing the ridge multiplier from 1 to 0.0001 together cut rejections to 27 (5.4%).** Either change alone still yielded 500 rejections. Replacing the Gamma approximation with the full weighted chi-square reference changed no default decisions.

## Null rejections out of 500

| Regression | Ridge multiplier | Fresh Gamma | Fresh weighted χ² | Replay Gamma | Replay weighted χ² |
| --- | ---: | ---: | ---: | ---: | ---: |
| Additive, default | 1 | 500 | 500 | 500 | 500 |
| Additive | 0.0001 | 500 | 500 | 500 | 500 |
| Stratum-specific slopes | 1 | 500 | 500 | 500 | 500 |
| Stratum-specific slopes | 0.0001 | 27 | 27 | 21 | 21 |
| Known X distribution, default Y regression | 1 | 18 | 16 | 20 | 20 |

The [GFCM continuous–continuous design](https://arxiv.org/html/2608.15332v1#S5.SS7) uses 2,000 observations per dataset. Under the null, X and Y are independent given a Gaussian variable Zc and a three-level categorical variable Zk. The replay uses the [previous evaluation seeds](../gfcm-cc-ffci-rank/README.md) 1000–1499. The fresh evaluation uses seeds 5000–5499 from the same generator. Each seed also produces a spread alternative where X affects the conditional standard deviation of Y. All settings rejected every spread alternative in both sets. For settings that also rejected every null, this gives no evidence of useful discrimination.

On the fresh nulls, the two regression changes together reduced rejection by 94.6 percentage points (paired 95% bootstrap interval 92.6–96.4). The observed Type I error of 5.4% has a 95% Wilson interval of 3.74%–7.74%. We chose the smaller multiplier as a diagnostic contrast. The experiment does not establish that this setting controls Type I error in other designs.

## What changed in the regression

The [pinned Tetrad implementation](https://github.com/cmu-phil/py-tetrad/blob/acd876e87223452709516bc9037a04087e92244b/pytetrad/resources/tetrad-current.jar) regresses the features of X and of (Y, Z) on 100 continuous Fourier features of Zc and three standardized indicators of Zk. The indicators allow different intercepts. The slopes on the continuous features are shared. We retained the same feature draws, scaling and bandwidths, then added interactions between the continuous features and two orthogonal contrasts of Zk. We kept the absolute ridge penalty fixed across designs at each multiplier. Adding columns can still change the effective shrinkage.

Why might the interaction matter? In the [generator](https://github.com/averinpa/gfcm/blob/87ef91def09b683b52ab04ddf505f2b407f41e53/experiments/dgp.py), X given Z is Gaussian with mean $m=0.8 Z_c + Z_k - 1$ and variance one. For fixed frequency $w$ and phase $b$, the conditional mean of $\cos(wX+b)$ is $e^{-w^2/2}\cos(wm+b)$. The slope in Zc can therefore depend on Zk even though the mean of X is additive.

The last row uses this formula to replace only the X regression. The regression for (Y, Z) stays at its default. We hold the observed scaling and bandwidth fixed and integrate over a new X given Z. This control requires the generator and does not account for how the fitted feature map depends on the observed sample.

## What changed in the reference distribution

Each fit supplies one statistic and one set of positive eigenvalues. Gamma matches the first two moments of the weighted sum of independent χ² variables with one degree of freedom each. [Davies’ method](https://cran.r-project.org/package=CompQuadForm) evaluates the full sum using the same weights. Both are approximations to the finite-sample null. This comparison concerns decisions at 5%. The [numerical tail analysis](../gfcm-cc-ffci-rank/README.md) separately explains the zero p-values.

The two references disagreed on 2 of 10,000 paired fits. Both were fresh nulls in the known-X control, rejected only by Gamma. Imhof integration confirmed the Davies decisions on 24 fits, including both disagreements and every case within 0.001 of the threshold. Seven Imhof estimates were slightly negative within the reported numerical error near zero. The largest absolute difference between the two integration methods was below 2.5 × 10⁻⁹. All 1,000 archived inputs, native statistics and native p-values matched the previous replay exactly.

[Rejection rates and intervals](metrics.csv) · [Paired changes](paired.csv) · [Verification](verification.json) · [Independent counts](independent-check.csv) · [Manifest](../../../suites/gfcm-cc-ffci-factors.json) · [Reproduction](../../../docs/reproduction.md#separate-ffci-regression-and-reference-distribution-effects)
