# CMIknn

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider this continuous-data comparison when nearby observations in Z are informative and you want to test dependence beyond residual covariance. Check the Type I error for a similar conditioning dimension before interpreting power.

**Working model or statistic.** Rank-based nearest-neighbor conditional mutual information with local permutations.

## Evidence from the benchmark

**Strengths.** For the short tail-coupling holdout at n = 192, tail-agreement power was 15.5% with 6.25% Type I error after calibration on independent nulls. All 800 evaluation calls completed across the null and both alternatives.

**Limitations.** In the short copula holdout at n = 144, native Type I error was 10.5%, and directional power was 0.5% both at the native cutoff and after independent null calibration. On the extension tail design at n = 192, median warm null-call time was 1.39 seconds.

[Holdout Type I error, power, and completion](../../results/holdout-frozen/summary/metrics.csv) · [Extension tail comparison and timing data](../../results/extension-accuracy/accuracy/README.md#continuous-tail-dependence)

**Tuning.** The benchmark uses one Tigramite configuration and does not vary the estimation or shuffle neighborhood size.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="cmiknn-tigramite"></a>

### CMIknn with local permutation

`cmiknn_tigramite` · tigramite==5.2.10.1 + numba==0.63.1 · Minimum conditioning variables 0.

rank transform, k=max(1,floor(0.2*n)), Chebyshev distance, 5 neighbors for local X permutation, 199 empirical surrogates, global i.i.d. X permutation when Z is empty, one cKDTree worker, a uint32-range integer seed drawn from the supplied NumPy generator.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 8.5–10.5% [3] | × [3]<br>85.40% repeat | **Unstable grade** · With screen · Standard [6] †<br>45.90% repeat<br>1/2 changed<br>No screen · Standard [6] · Stability untested | 6.2% | -1.2 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Weak.
