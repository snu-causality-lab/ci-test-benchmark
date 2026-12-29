# Does the regression model change null rejection in GCM?

**With 100 covariates under reinforcement, GCM rejected 39.40% of nulls when cross-validation chose only the kernel ridge penalty.** Letting it also choose the Gaussian width lowered rejection to **34.35%**. Including lasso lowered it to **8.05%**. The linear Gaussian design favors sparse regression. Even with that option, rejection exceeded the nominal 5% level in this setting.

## Native Type I error at nominal 5%

Each percentage uses 2,000 null datasets. Brackets give simultaneous 95% intervals from two-sided exact binomial intervals with Bonferroni correction across all 18 rates. The last column gives reinforcement minus near cancellation in percentage points with **pointwise** 95% percentile intervals from 2,000 paired bootstrap samples.

| Covariates | Candidate set | Near cancellation | Reinforcement | Change in points |
| ---: | --- | ---: | ---: | ---: |
| 20 | Kernel ridge | 5.65% [4.22, 7.36] | 6.30% [4.79, 8.09] | +0.65 [0.00, 1.30] |
| 20 | Lasso | 5.30% [3.92, 6.97] | 6.05% [4.57, 7.81] | +0.75 [0.10, 1.40] |
| 20 | Combined | 5.25% [3.88, 6.91] | 5.95% [4.48, 7.70] | +0.70 [0.05, 1.35] |
| 50 | Kernel ridge | 5.80% [4.35, 7.53] | 14.35% [12.10, 16.83] | +8.55 [7.25, 9.85] |
| 50 | Lasso | 5.00% [3.66, 6.63] | 7.00% [5.41, 8.87] | +2.00 [1.00, 3.00] |
| 50 | Combined | 5.00% [3.66, 6.63] | 7.00% [5.41, 8.87] | +2.00 [1.00, 3.00] |
| 100 | Kernel ridge | 5.85% [4.40, 7.59] | 34.35% [31.20, 37.60] | +28.50 [26.45, 30.55] |
| 100 | Lasso | 4.75% [3.45, 6.35] | 8.05% [6.34, 10.03] | +3.30 [2.25, 4.45] |
| 100 | Combined | 4.75% [3.45, 6.35] | 8.05% [6.34, 10.03] | +3.30 [2.25, 4.45] |

For reinforcement, none of the nine simultaneous upper limits fell at or below 7.5%. The lower limit exceeded 10% for kernel ridge at 50 and 100 covariates. The other seven comparisons fell between these criteria. The intervals describe sampling uncertainty conditional on these retrospectively chosen designs.

At 100 covariates under reinforcement, combined selection chose lasso for X in all 2,000 samples and for Y in 1,995. Relative to [tuning the penalty alone](../cv/README.md), the decrease was 31.35 points [29.20, 33.35] with combined selection and 5.05 points [3.15, 6.95] with kernel ridge. Both intervals use the same paired bootstrap. For combined selection, reinforcement alone led to rejection in 94 pairs and near cancellation alone in 28.

## What changed?

Each dataset has 256 rows and only two active covariates among 20, 50 or 100. All procedures get every covariate, without information on which matter. Reversing one coefficient in the linear model for Y increases marginal covariance from .03 to .33. The two endpoints are conditionally independent in both designs.

We used the same folds as the [penalty-only study](../cv/README.md). Each endpoint independently minimizes five-fold squared prediction error. We compared three candidate sets.

* **Kernel ridge** with a Gaussian width equal to 0.5, 1 or 2 times the median width and four penalties per width.
* **Lasso** with five penalties from one half to one thirty-second of the smallest penalty that sets all slopes to zero.
* **Combined selection** from all 17 candidates. X and Y can use different regression methods.

All tuning quantities come from each fold's training rows. We refit on all observations and apply the same normal reference to the in-sample residual covariance. The sparse linear model suits these particular designs. The results concern native Type I error under these two nulls. They do not establish power or performance in a graph search.

[Design](../../../docs/gcm-model-plan.md) · [Counts and intervals](rates.csv) · [Joint choices](choices.csv) · [Paired differences](contrasts.csv) · [Shared costs](costs.csv) · [Checks](summary.json)

## Checks and costs

All 12,000 datasets yielded results for all three procedures without recorded warnings. The median-width losses, penalty choices and decisions matched the earlier cross-validation archive on all 12,000 datasets. Separate implementations of the kernel equations and the lasso solver checked predictions, losses and refits on the first replicate of each sign and dimension.

Three of 150 Slurm blocks exceeded the initial eight-minute wall-time allocation. We reran only those three blocks with the same code and seeds and a longer limit. All completed. The [cost table](costs.csv) covers the completed attempts only. Each worker used one CPU. Median time per dataset for all three procedures together ranged from 52 to 68 ms across the six cells. Peak worker memory reached 132.4 MiB. The procedures share regression fits, so these measurements cannot separate their individual costs.

## Reproduction

See the [combined replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches), [v2.12.0 archives](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.12.0) and [release checksums](../../frequency/balanced/SHA256SUMS). For this comparison alone, use the [one-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) with a fresh working directory. The summary checks both archive digests and compares the five output files byte for byte.

```bash
mkdir -p "$work"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
cv="$work/gcm-cv-v2.11.0.tar.gz"
model="$work/gcm-model-v2.12.0.tar.gz"
curl -fL "$base/v2.11.0/${cv##*/}" -o "$cv"
curl -fL "$base/v2.12.0/${model##*/}" -o "$model"
ci_trial extension.gcm_model_summary "$model" "$cv" "$work/model-replay" --verify
```

For fresh trials, run the first command below for each index from 0 through 149, then run the second command once. The summary uses the previous cross-validation archive to check the median-width results.

```bash
ci_trial extension.gcm_model "$work/model-raw" "$index"
ci_trial extension.gcm_model_summary "$work/model-raw" "$cv" "$work/model-table" --archive "$work/model-fresh.tar.gz"
```
