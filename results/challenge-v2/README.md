# CI tests under dimensionality, sparse strata, and mixed covariates

Follow-ups test [opposite directions of dependence](../direction/README.md), [binary nulls with stronger marginal association](../binary-sign/README.md) and [six KCI configurations](../kci-screen/README.md) on paired data.

See the [two later KCI and unadjusted comparisons](../../docs/ci-tests/README.md#continuous-inputs) on these draws and the [separate paired experiment](../sign-extension/README.md) on near cancellation and reinforcement.

The standalone comparison covers **17 settings, 20,400 distinct datasets, and 96,000 completed test calls**. Each setting has 240 reference nulls, 240 evaluation nulls, and 240 draws for each alternative. Every candidate receives the same observations. The dimension comparisons share endpoints and the original covariate columns as additional irrelevant variables enter. [Frozen design](../../docs/evaluation-plan-v2.md#new-standalone-comparisons) · [Manifest](../../suites/challenge-v2.json)

[Rates and costs](rates.csv) · [Paired differences](paired.csv) · [Common comparison coverage](coverage.csv) · [Type I error tables by input type](../../docs/ci-tests/README.md#native-type-i-error-on-shared-data)

## Which comparisons apply to my data?

The 11 configurations below form three fixed panels. The first method in each row is the reference for paired differences. The panels keep the same methods as the mechanism changes, including settings where their assumptions may fail. This evaluation is separate from the [38-configuration guide](../../docs/ci-tests/README.md).

| Input type | Configurations | Interpretation |
| --- | --- | --- |
| Continuous, 12 settings | [Fisher Z](../../docs/ci-tests/fisher-z.md), [OLS and kernel GCM](../../docs/ci-tests/gcm.md), [RCoT](../../docs/ci-tests/rcot.md) and [median-bandwidth RBF KCI](../../docs/ci-tests/kci.md#kci-rbf-median) | Joint Gaussian data provide a control for partial correlation. The other designs stress linear regression, conditional mean estimation and kernel choices. |
| Binary, 2 settings | [Asymptotic and permutation G²](../../docs/ci-tests/g2.md), [DG likelihood ratio](../../docs/ci-tests/dg-lrt.md) and [GFCM](../../docs/ci-tests/gfcm.md) | The number of possible conditioning strata rises from four to 64 while the sample size stays at 256. |
| Mixed conditioning variables, 3 settings | [GFCM](../../docs/ci-tests/gfcm.md), [FFCI](../../docs/ci-tests/ffci.md), [DG likelihood ratio](../../docs/ci-tests/dg-lrt.md) and [RBF × equality KCI](../../docs/ci-tests/kci.md#kci-rbf-delta) | Two covariates are continuous and two are nominal. Both endpoints, one endpoint or neither endpoint is continuous. |

The two local alternatives set the latent innovation correlation to 1.5/√n or 3/√n. The localized alternative has correlation 0.75 in a [prespecified region](../../docs/evaluation-plan-v2.md#new-standalone-comparisons) and zero elsewhere. Thresholding changes the observable strength of the binary effects. Compare power within a setting.

## Type I error at nominal 5%

**Follow-up on KCI.** The following figure uses one dense implementation. Our [40-setting comparison and fresh replication](../kci-dimension/README.md) show which changes reduced overrejection and where they led to underrejection.

[![Native Type I error for five continuous tests at four conditioning dimensions, with separate linear Gaussian and curved mean panels](size.svg)](size.svg)

- **KCI with median RBF bandwidths was sensitive to dimension.** In the linear Gaussian setting, rejection rose from 6.7% [3.8%, 10.0%] with two conditioning variables to 240 of 240 nulls with 100. The same configuration rejected 240 of 240 curved-mean nulls with 100 conditioning variables. Independent null calibration gave attained sizes of 2.9% [1.2%, 12.1%] and 5.4% [0.8%, 11.2%], respectively, at that dimension. [Rates](rates.csv) · [Configuration](../../docs/ci-tests/kci.md#kci-rbf-median)
- **Nonlinear means affected regression-based tests.** With curved means and 256 observations, native rejection for kernel ridge GCM rose from 5.4% [2.9%, 8.3%] at two conditioning variables to 36.7% [30.4%, 42.5%] at 100. Fisher Z rejected 44.2% and 27.1% on the same nulls. Under the stronger local alternative, calibrated power for kernel ridge GCM fell from 81.7% [70.8%, 88.3%] to 43.3% [29.6%, 62.1%]. Its attained null rejection after calibration also fell from 3.33% to 1.67%, below the comparison band at 100 variables. [Rates](rates.csv)
- **Asymptotic G² overrejected in sparse binary strata.** With 256 observations and six binary conditioning variables, native rejection was 77.5% [72.1%, 82.5%] for the asymptotic test and 5.8% [2.9%, 8.8%] for the permutation test. The asymptotic test rejected 5.0% [2.5%, 7.9%] with two conditioning variables. [Rates](rates.csv) · [G² configurations](../../docs/ci-tests/g2.md)

## What happens if we ignore Z?

Four linear and two binary settings use two common causes with opposing contributions to marginal covariance. In the linear model the contributions sum to 0.18 − 0.15 = 0.03. The binary model thresholds the same latent equations with binary covariates. This weak marginal association can make a test that ignores Z look effective under conditional independence.

| Settings at n = 256 | Fisher Z ignoring Z, rejections under the CI null | Fisher Z adjusting for all covariates |
| --- | --- | --- |
| Linear, d = 2, 20, 50, 100 | 24/240 (10.0%, Wilson 95% interval 6.8–14.4%) | 7.5%, 7.9%, 6.7%, 8.3%, respectively |
| Binary, d = 2, 6 | 12/240 (5.0%, 2.9–8.5%) | Outside the original binary panel |

The marginal control tests zero correlation and uses a Gaussian reference even for the binary example. Its rates describe this control under a CI null. Within each row all dimensions reuse X and Y, so each unadjusted count uses just 240 distinct draws. The [paired sign change](../kci-controls/README.md) probes stronger confounding. [Counts, paired contrasts and alternative results](../size-selection/challenge-marginal.csv) · [Replay](../size-selection/README.md#reproduce)

## Power and common comparison coverage

The original secondary comparison retained **6 of 17 settings** with every candidate inside the 2.5–7.5% attained-size band. All 17 had complete calls. Even independent draws from a continuous null distribution miss the band 16.12% of the time per method at these budgets. The screen can change the direction of a power difference. [Paired example with and without screening](../size-selection/README.md#a-paired-example-on-the-same-five-tests) · [Exclusion probabilities](../size-selection/README.md#how-often-can-the-screen-exclude-a-valid-test)

In the semi-synthetic setting with two binary endpoints, FFCI had 40.8% calibrated power under the stronger local alternative and GFCM had 27.5%. The paired difference was **13.3 percentage points** [6.3, 22.9]. Their attained sizes were 7.5% and 6.7%, respectively. The semi-synthetic settings use empirical covariates and simulated endpoints. [Paired differences](paired.csv) · [Palmer penguins provenance](../../extension/challenge-data/README.md)

Intervals are pointwise 95% bootstrap intervals conditional on the generators or empirical covariate pool. The calibrated intervals resample reference nulls and evaluation draws independently and keep the same draw indices across methods. Values at the boundary of the finite sample, such as 240 of 240 rejections, are reported with their counts. Results apply to the tested configurations and mechanisms. Calibration uses simulated reference data from the same null mechanism.

## Reproduce

Use the [benchmark environment](../../docs/reproduction.md) from the repository root. Run the 136 shards in a Slurm array indexed from 0 through 135 with one CPU requested per task. Point `work` to a writable directory on the compute host. Set numerical library thread limits before launching the backend workers.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python extension/one_cpu.py -m extension.challenge "$work/challenge-raw" "$SLURM_ARRAY_TASK_ID"
```

After all shards finish, summarize and check them in fresh output paths on a compute node.

```bash
python -m extension.challenge_summary "$work/challenge-raw" "$work/challenge-tables"
python -m extension.check_challenge "$work/challenge-raw" "$work/challenge-tables" "$work/challenge-check.json"
python -m extension.plot_challenge "$work/challenge-tables/rates.csv" "$work/challenge-size.svg"
```

The [independent replay](independent.json) reconstructs every dataset, verifies 8,400 shared-dimension comparisons and recomputes the 320 rate rows. The [numerical checks](nulls.json) separately recompute the median-RBF KCI and asymptotic G² p-values on 3,360 evaluation nulls. All rejection decisions agreed. The largest absolute p-value difference was below 1.8 × 10⁻¹⁰.

To replay the numerical check against the original raw shards pinned by the [run receipt](summary.json), use the following command. Runtime and process memory can vary across fresh runs.

```bash
python -m extension.check_nulls "$archived_challenge_raw" "$work/challenge-nulls-check.json"
```
