# Does a near-nominal KCI result carry over after a coefficient changes sign?

This retrospective comparison uses two published experiments. The [40-configuration study](../results/kci-dimension/README.md) and [two of the six sign comparisons](../results/kci-controls/README.md) were visible when we chose this question. The [manifest](../suites/kci-screen.json) fixes the filter and the six configurations before extending the other four to both signs.

## Which configurations enter?

Use [case 3](../results/kci-dimension/rates.csv) only, with linear Gaussian conditional means, 256 observations and 100 conditioning variables. Include every configuration with complete null calls and **6 through 18 rejections in 240 trials** at nominal 5% (native rejection between 2.5% and 7.5%, inclusive). This criterion uses the evaluation nulls directly. It differs from the original development procedure that also considered power.

| Kernel choice, ridge 1 | Gamma rejections | Spectral rejections |
| --- | ---: | ---: |
| Z width ×4 | 9 | 8 |
| Balanced | 18 | 16 |
| Balanced and Z width ×2 | 12 | 10 |

The highlighted Balanced configuration with doubled Z width and a Gamma reference drew attention because its observed rate was exactly 5% (12/240). The two null approximations for each kernel use the same statistic. These six rows represent three related kernel choices and share observations.

## Paired comparison

Reuse the [v2.2.0 sign experiment](../suites/kci-controls.json). Each sign has 2,000 null datasets independent of the 240 screening draws. The sign change raises marginal covariance from 0.03 to 0.33 while preserving conditional independence. Hold the draws, implementations and seeds fixed. The spectral approximation uses 999 draws and the original sign-specific seeds. The comparison pairs datasets across signs. Monte Carlo draws for the spectral reference can differ across signs.

Report every qualifying configuration. Show native rejection under each sign, Wilson 95% intervals, failures and worst-case bounds. Estimate reinforcement minus cancellation using the original 2,000 paired bootstrap samples. Leave the paired contrast unavailable if any call fails. Count membership in the same descriptive band separately on each sign and jointly, requiring complete calls. The rates and intervals are pointwise. The screen provides no evidence of uniform size control or comparative power.

Verify all 4,000 data hashes against the original archive. For the two repeated Gamma configurations require numerical agreement with the archived p-values to absolute tolerance $10^{-10}$ and identical decisions at 5%.
