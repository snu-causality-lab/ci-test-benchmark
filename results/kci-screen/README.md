# How did the six KCI settings near 5% respond to a sign change?

The six rows here exclude 16 configurations that rejected less than 2.5% of the earlier nulls. See the [expanded comparison of size and power](../kci-conservative/README.md) for those settings.

**All six stayed within 2.5–7.5% when the two common causes nearly cancelled. None stayed within that range when their effects reinforced each other.** Native rejection under conditional independence rose from 3.30–4.95% to 12.40–57.40%. All six use this benchmark's dense implementation with ridge 1. Three related kernel choices each have two null approximations. See the [separate causal-learn results](../sign-dimensions/README.md).

[Selection plan](../../docs/kci-screen-plan.md) · [Rates and costs](rates.csv) · [Paired differences](contrasts.csv) · [Replay instructions](../../docs/selection-replay.md)

## Which settings entered?

We chose this retrospective analysis after seeing the [40-configuration study](../kci-dimension/README.md) and the [earlier sign comparisons](../kci-controls/README.md). The Balanced configuration with doubled Z width and a Gamma reference had drawn attention because it rejected exactly 12 of 240 nulls (5%). Here we include **every configuration with 6 through 18 rejections** in that same [linear evaluation setting](../kci-dimension/rates.csv), including both endpoints. The original [development procedure](../kci-dimension/README.md#independent-tuning-and-calibrated-power) also considered power.

The two Balanced rows with Gamma references had already been evaluated under both signs. We repeated them and evaluated the other four settings on the same datasets. These 2,000 paired draws are independent of the 240 screening draws.

## Native Type I error at 5%

Each dataset has 256 observations and 100 independent standard normal covariates. Only the first two, A and B, affect the endpoints. The conditional mean of X is 0.6A − 0.3B. Changing the conditional mean of Y from 0.3A + 0.5B to 0.3A − 0.5B raises the marginal covariance from 0.03 to 0.33. The two independent noise vectors and all covariates stay fixed within each pair.

| Kernel choice | Reference | Screen, out of 240 | Cancellation | Reinforcement | Increase in percentage points |
| --- | --- | ---: | ---: | ---: | ---: |
| Z width ×4 | Gamma | 9 | 71 (3.55%)<br>[2.82, 4.45] | 254 (12.70%)<br>[11.31, 14.23] | +9.15 [7.55, 10.75] |
| Z width ×4 | Spectral | 8 | 66 (3.30%)<br>[2.60, 4.18] | 248 (12.40%)<br>[11.03, 13.92] | +9.10 [7.55, 10.70] |
| Balanced | Gamma | 18 | 99 (4.95%)<br>[4.08, 5.99] | 585 (29.25%)<br>[27.30, 31.28] | +24.30 [22.20, 26.25] |
| Balanced | Spectral | 16 | 86 (4.30%)<br>[3.50, 5.28] | 540 (27.00%)<br>[25.10, 28.99] | +22.70 [20.70, 24.70] |
| Balanced and Z width ×2 | Gamma | 12 | 91 (4.55%)<br>[3.72, 5.55] | 1,148 (57.40%)<br>[55.22, 59.55] | +52.85 [50.45, 55.10] |
| Balanced and Z width ×2 | Spectral | 10 | 76 (3.80%)<br>[3.05, 4.73] | 1,101 (55.05%)<br>[52.86, 57.22] | +51.25 [48.95, 53.50] |

Each sign column gives rejections out of 2,000, the percentage and its Wilson 95% interval. The final column subtracts cancellation from reinforcement and gives a percentile interval from 2,000 paired bootstrap samples. All intervals are pointwise. All 24,000 calls completed.

## What the comparison covers

All six use dense Gaussian kernels and ridge 1 on the unnormalized conditioning Gram matrix. **Balanced** divides the standardized Z coordinates by √100 inside the joint (X, Z) kernel, then recomputes its median bandwidth. The first two rows keep the standardized coordinates at unit variance. The ×2 and ×4 multipliers apply only to the separate Z kernel's median width. [Exact configurations](../../suites/kci-dimension.json)

For each kernel, **Gamma** matches the first two null moments. **Spectral** uses 999 simulated draws from a weighted chi-square distribution and an inclusive rank with one added to numerator and denominator. The statistic is the same within each pair of rows. The [original seeding rule](../../extension/kci_controls.py) gives the spectral draws different seeds across signs.

The near-cancellation screen gave little assurance about the reinforcement design. The six comparisons are statistically dependent because they share data and test statistics. Other KCI implementations can behave differently. For example, empirical causal-learn KCI fell below the screen with 3/240 rejections and gave [0.65% and 7.15% on the paired nulls](../sign-extension/README.md). This study measures neither power nor performance during graph search.

## Verification and data

The [summary code](../../extension/kci_screen_summary.py) matched all 4,000 dataset hashes to the [v2.2.0 controls](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.2.0). It checked 8,000 repeated Gamma answers and 36 numerical probes using a separate eigenbasis implementation. The checks require absolute differences at most 10⁻¹⁰ and identical decisions at 5%. [Run record](summary.json)

The [v2.5.0 release](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.5.0) provides the trials in `kci-screen-v2.5.0.tar.gz`. [SHA256SUMS](SHA256SUMS) covers all three release assets. The [replay instructions](../../docs/selection-replay.md) describe how to verify them and regenerate the tables.
