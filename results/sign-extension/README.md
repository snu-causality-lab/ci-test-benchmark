# How common causes affect four CI configurations

[Follow-up study · Sign changes with two to 100 covariates](../sign-dimensions/README.md)

When two common causes reinforced each other, RCoT rejected **48.55%** of nulls, up from **20.40%** under near cancellation. Kernel ridge GCM rose from **9.20%** to **14.65%**. We held the data and method randomness paired. A change in the outcome equation alone altered these rates.

The kernel ridge rate crossed the original OLS GCM rate of 13.10%. This ordering depends on how the residual products are standardized. A [post hoc degrees-of-freedom diagnostic](ols.md) brought OLS GCM to 5.30% in both cases. We retain the original configurations below.

[Design and analysis plan](../../docs/sign-extension-plan.md) · [Rates, intervals and resources](rates.csv) · [Paired contrasts](contrasts.csv) · [Earlier KCI controls](../kci-controls/README.md) · [Reproduce](../../docs/paired-replay.md)

## What changed?

For each of 2,000 pairs of datasets, we held fixed 256 observations of 100 covariates and both independent noise vectors. Only the first two covariates, A and B, enter the conditional means. The mean of X is 0.6A − 0.3B. Changing the mean of Y from 0.3A + 0.5B to 0.3A − 0.5B raises the marginal covariance from 0.03 to 0.33 while preserving conditional independence.

| Test | Cancellation | Reinforcement | Change in percentage points (paired 95% interval) |
| --- | ---: | ---: | ---: |
| [OLS GCM](../../docs/ci-tests/gcm.md#gcm-linear) | 262/2,000 (13.10%) | 262/2,000 (13.10%) | 0.00, no discordant pairs |
| [Kernel ridge GCM](../../docs/ci-tests/gcm.md#gcm-krr) | 184 (9.20%) | 293 (14.65%) | +5.45 [4.05, 6.80] |
| [RCoT](../../docs/ci-tests/rcot.md) | 408 (20.40%) | 971 (48.55%) | +28.15 [25.25, 30.80] |
| [Empirical causal-learn KCI](../../docs/ci-tests/kci.md#kci-causal-learn) | 13 (0.65%) | 143 (7.15%) | +6.50 [5.45, 7.65] |
| [Fisher Z, all covariates](../kci-controls/controls.csv) | 108 (5.40%) | 108 (5.40%) | 0.00, no discordant pairs |

All denominators are 2,000. Fisher Z comes from the earlier experiment on the same draws. The [earlier KCI settings](../kci-controls/README.md) and the four additions were chosen at different times. This extension reuses the archived samples. It gives a paired comparison without independent replication of these results.

The kernel ridge minus OLS contrast was −3.90 points [−4.85, −2.95] under cancellation and +1.55 [0.10, 3.05] under reinforcement. The difference between those contrasts was +5.45 [4.05, 6.80]. Its interval crosses the five-point margin specified for this follow-up. These are pointwise percentile intervals from 2,000 paired resamples. The small positive difference under reinforcement deserves particular caution across multiple comparisons.

There is a simple reason why the OLS results coincide. Subtracting B from Y changes only a component in the span of the regressors. The fitted OLS residuals therefore stay the same up to rounding. This invariance does not guarantee a 5% rejection rate. No OLS decisions changed, which gives an exact one-sided 95% upper bound of 0.15% on the discordance probability.

## Power needs the corresponding null rate

Under the alternative the two endpoint innovations have correlation 3/16. Each result uses 2,000 additional datasets per sign. Rates use the methods' own p-values at 5%.

| Configuration | Power under cancellation | Power under reinforcement | Null rejection under reinforcement |
| --- | ---: | ---: | ---: |
| OLS GCM | 77.65% | 77.65% | 13.10% |
| Kernel ridge GCM | 77.65% | 90.80% | 14.65% |
| RCoT | 60.75% | 93.35% | 48.55% |
| Empirical causal-learn KCI | 46.30% | 81.75% | 7.15% |

For example, RCoT rejected nearly half the nulls in the reinforcement model. Its 93.35% power cannot be interpreted as an advantage at equal size. Compare these results with the [dimension study](../../docs/ci-tests/README.md#continuous-inputs) and the [graph searches](../nonlinear-graphs/README.md) for distinct questions.

## Checks

All 32,000 calls returned valid p-values. The [analysis](../../extension/sign_extension_summary.py) checks the data hashes of all 8,000 datasets against the earlier trial archive. A [separate implementation](../../extension/sign_extension_check.py) reconstructs the data, checks seeds and counts, verifies the contrasts and compares 48 numerical answers using alternative linear algebra or direct calls to the pinned backend. No probed decisions changed. [Run record](summary.json) · [Independent checks](independent.json)
