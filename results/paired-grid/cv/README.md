# Does prediction-based tuning prevent excess rejection in kernel ridge GCM?

The [fresh replication](fresh/README.md) tests the 50-covariate comparison on 2,000 new pairs with new folds.

**At 100 covariates, GCM with cross-validated penalties rejected 6.00% of nulls under near cancellation and 39.40% under reinforcement.** The increase persisted when each regression chose its penalty by prediction error alone. In 704 pairs the test rejected only under reinforcement. In 36 it rejected only under near cancellation.

## Native Type I error at nominal 5%

Each rate uses 2,000 null datasets. Brackets show simultaneous 95% intervals for the six rates, using two-sided exact binomial intervals with Bonferroni adjustment. The last column gives reinforcement minus near cancellation in percentage points with **pointwise** 95% intervals from 2,000 paired bootstrap samples.

| Covariates | Near cancellation | Reinforcement | Change in points |
| ---: | ---: | ---: | ---: |
| 20 | 4.75% [3.58, 6.15] | 10.90% [9.14, 12.86] | +6.15 [4.90, 7.35] |
| 50 | 5.15% [3.93, 6.59] | 18.15% [15.93, 20.53] | +13.00 [11.35, 14.60] |
| 100 | 6.00% [4.68, 7.54] | 39.40% [36.52, 42.33] | +33.40 [31.25, 35.55] |

The simultaneous lower limit under reinforcement exceeded 10% at 50 and 100 covariates. At 20 the interval included 10%. Under near cancellation, the entire interval fell inside 2.5–7.5% at 20 and 50 covariates. At 100 the upper limit was just above 7.5%. Only the 50-covariate comparison met both criteria. These intervals describe Monte Carlo uncertainty for the six rates conditional on our retrospective choice of designs.

## What if we change the regression model?

With the [same folds and wider candidate sets](../model/README.md), the 100-covariate reinforcement rate fell to 34.35% when we varied both width and penalty. It fell to 8.05% when the candidate set also included lasso. These two linear nulls particularly favor sparse linear regression.

## Comparison with fixed penalties

On the same 100-covariate samples under reinforcement, holding the penalty at .001 for both regressions gave 14.65% rejection and .01 gave 77.75%. Cross-validation raised rejection by 24.75 points [22.75, 26.70] relative to .001 and lowered it by 38.35 points [36.30, 40.45] relative to .01. It chose different penalties for X and Y on 1,044 of those 2,000 datasets. The intervals are pointwise paired bootstrap intervals.

The development study chose .01 at 20 covariates and .001 at 50 and 100. Cross-validation changed the corresponding reinforcement rates by −4.05, +9.70 and +24.75 points. Neither the sign nor the magnitude of that comparison is uniform across dimensions. These findings concern the specific kernel, penalty grid, data and refitting rule used here.

## What changed?

Each dataset contains 256 observations. We kept the sampled covariates and endpoint innovations fixed within pairs. Changing the sign of one coefficient raised the marginal covariance from .03 to .33 without violating conditional independence. Only two covariates affect the endpoints.

The [earlier selection procedure](../README.md) used separate labeled simulations. Here each endpoint chooses its own penalty from .001, .0001, .01 and .1 using five-fold prediction error on the observed data. Folds are common across endpoints, dimensions and signs. Each training set determines the scaling, Gaussian kernel width and centering for its validation rows. The regression adds the training sample size times the penalty to the Gram diagonal.

We refit the two regressions on all observations. The test uses in-sample residuals with the original normal reference. Cross-validation selects regression penalties and gives no guarantee about the null distribution of their residual covariance. The study evaluates size only. It reuses draws seen in earlier analyses.

[Design](../../../docs/gcm-cv-plan.md) · [Counts, intervals and costs](rates.csv) · [Joint penalty counts](choices.csv) · [Paired differences](contrasts.csv) · [Verification](summary.json)

## Checks and costs

All 12,000 tests completed without recorded warnings. Median wall times were 16–29 ms per call across the six cells. The timer covers selection and the final test. The worker's peak memory, up to 87.4 MiB, includes earlier work in the same process. Separate checks outside the timer compared 48,000 fixed-penalty p-values with the [original archive](../SHA256SUMS) to absolute tolerance 10⁻¹⁰ and required identical decisions. An independent implementation with an explicit intercept matched prediction losses, selected penalties and p-values on the first replicate of each sign and dimension.

## Reproduction

See the [combined replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) and [release checksums](SHA256SUMS). To replay just this comparison, use the [one-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and a fresh working directory. The summary checks the two archive hashes and compares all four output files byte for byte.

```bash
mkdir -p "$work"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
grid="$work/paired-grid-v2.10.0.tar.gz"
cv="$work/gcm-cv-v2.11.0.tar.gz"
curl -fL "$base/v2.10.0/${grid##*/}" -o "$grid"
curl -fL "$base/v2.11.0/${cv##*/}" -o "$cv"
ci_trial extension.gcm_cv_summary "$cv" "$grid" "$work/cv-replay" --verify
```

To repeat the experiment, run the first command below for each index from 0 through 149, then the second command once. The summary uses the original paired grid archive to check the fixed fits.

```bash
ci_trial extension.gcm_cv "$work/cv-raw" "$index"
ci_trial extension.gcm_cv_summary "$work/cv-raw" "$grid" "$work/cv-table" --archive "$work/cv-fresh.tar.gz"
```
