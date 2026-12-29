# Weighted generalised covariance measure (WGCM)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider WGCM for continuous endpoints and smooth additive conditional means when the residual association may switch sign with the covariates.

**Working model or statistic.** Weighted cross-moments after GAM conditional mean fits.

## Evidence from the benchmark

**Strengths.** WGCM had 93.5% calibrated power for the sign-switching copula at n = 144 with two conditioners and 100.0% at n = 288 with seven.

**Limitations.** Calibrated power on the four tail-dependence alternatives ranged from 3.0% to 5.0%. The measured configuration requires nonempty continuous Z.

[Holdout rejection rates and runtime](../../results/holdout-frozen/summary/metrics.csv) · [Holdout designs and sample sizes](../../suites/holdout-frozen.json) · [WGCM method and source paper](../../docs/journal-methods.md)

**Tuning.** The benchmark used the authors' fixed weights and one nuisance-fitting configuration.

**When does weighted GCM help?** Compare [WGCM, unweighted GCM and median KCI](../../results/shared-parent/weighted/README.md) on the same samples. WGCM uses additive regression and GCM uses kernel ridge regression here. Both the regression and the statistic change.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="wgcm-gam-author"></a>

### WGCM fixed weights with GAM nuisance fits

`wgcm_gam_author` · embedded R weightedGCM==0.1.2 via rpy2-rinterface==3.6.7 + rpy2-robjects==3.6.6 · Minimum conditioning variables 1.

authors' wgcm.fix, mgcv GAM conditional means, 7 sign weights per conditioning coordinate plus the constant weight, 499 null simulations. Requires at least one continuous conditioning variable.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 3.8–7.8% [5] | △ [5] †<br>69.10% repeat | **Unstable grade** · With screen · Standard [10] †<br>72.30% repeat<br>1/2 changed<br>No screen · Standard [10] · Stability untested | 78.8% | +5.4 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Strong.
