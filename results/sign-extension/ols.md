# How sensitive is the GCM comparison to OLS standardization?

**The reversal in null rejection disappears after rescaling OLS.** The [original contrast](contrasts.csv) between kernel ridge GCM and OLS GCM changed from −3.90 to +1.55 percentage points when one coefficient changed sign. With the diagnostic below, kernel ridge GCM rejected more often in both designs. Its own increase of 5.45 points is unchanged.

| Innovation correlation | Design | Original OLS | Rescaled OLS | Kernel ridge | Kernel ridge minus rescaled OLS, points [95% interval] |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 (null) | Cancellation | 13.10% | 5.30% | 9.20% | +3.90 [3.00, 4.90] |
| 0 (null) | Reinforcement | 13.10% | 5.30% | 14.65% | +9.35 [7.90, 10.80] |
| +3/16 | Cancellation | 77.65% | 62.65% | 77.65% | +15.00 [13.40, 16.65] |
| +3/16 | Reinforcement | 77.65% | 62.65% | 90.80% | +28.15 [26.20, 30.30] |

Each row contains 2,000 paired datasets. The rescaled OLS statistic rejected 106 nulls under each sign (Wilson 95% interval 4.40–6.37%). The difference intervals are pointwise percentiles from the original 2,000 paired resamples. The unequal null rates preclude an equal-size interpretation of the power differences. [Counts and intervals](ols.csv)

## Why try a different scale?

The [original GCM implementation](../../ci_benchmark/methods.py) computes a product of the two fitted residuals for each observation. It divides the mean product by the empirical standard deviation of the products and multiplies by $\sqrt{n}$. Here 256 observations support an intercept and 100 covariates. The OLS residuals therefore lie in a subspace of dimension 155.

Under the linear Gaussian null, let $M$ be the residual projection matrix and let $U_i$ be the product of the two residuals at observation $i$. Conditional on the design, the two residual vectors are independent, each with covariance $M$. Thus $\operatorname{Cov}(U_i,U_j\mid Z)=M_{ij}^2$. Summing over all pairs gives $\operatorname{Var}(\sum_i U_i\mid Z)=\operatorname{tr}(M^2)=155$. Treating the products as independent would retain only the diagonal terms. If all diagonal entries of $M$ were close to $155/256$, those terms would sum to roughly $155^2/256$.

This motivates a **post hoc diagnostic**. From each archived two-sided OLS p-value we recover $|z|=\Phi^{-1}(1-p/2)$ and multiply it by $\sqrt{155/256}$ before applying the same two-sided normal reference. This approximation ignores leverage variation and uncertainty in the denominator. It supplies no finite-sample guarantee. The [original results](README.md) and kernel ridge answers stay fixed.

## Reproduce

After [replaying the v2.3.0 paired archive](../../docs/paired-replay.md), run the [diagnostic](../../extension/ols_sensitivity.py) from the repository root with the same thread limits.

```bash
python -m extension.ols_sensitivity "$work/replay/raw/sign-raw" "$work/ols"
cmp "$work/ols/ols.csv" results/sign-extension/ols.csv
```

The script verifies the [archived shard hashes](summary.json), reconstructs each dataset and checks its hash against both GCM records. All 8,000 reconstructed designs had rank 101. The transformed p-values agreed with direct calculations using the fitted residual products to absolute tolerance $10^{-10}$, with identical decisions at 5%.
