# CMIknnMixed

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Try this nonparametric comparison when your query mixes continuous and categorical variables and you can declare their types. Use the study that matches the roles of the variables and the dependence of interest.

**Working model or statistic.** Nearest-neighbor conditional mutual information with mixed-type distances and local permutations.

## Evidence from the benchmark

**Strengths.** In the continuous–binary holdout at n = 360, independently calibrated power was 80.5% for graded dependence at an attained Type I error of 5.75%. In the typed nominal–nominal case at n = 192, native Type I error was 5.6% and all 240 evaluation calls completed.

**Limitations.** On the same continuous–binary holdout, calibrated power for the symmetric alternative was 2.5%. In the typed nominal–nominal case, native power was 31.2%, and on the mixed-sinks PC-Stable fixture it recovered no colliders in 16 draws at n = 120.

[Paired continuous–binary holdout results](../../results/holdout-frozen/summary/metrics.csv) · [Nominal endpoints with mixed conditioning](../../results/typed-mixed/accuracy/README.md#nominal-endpoints) · [Mixed-sinks PC-Stable results](../../results/graph-mixed/README.md)

**Tuning.** The benchmark pins the mixed estimator and neighborhood parameters without sweeping them.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="cmiknn-mixed"></a>

### CMIknnMixed with local permutation

`cmiknn_mixed` · tigramite==5.2.10.1, scikit-learn==1.8.0 · Minimum conditioning variables 0.

Uses declared observed types for multitype suites. legacy standalone schema is continuous X, binary Y, and continuous/binary alternating Z starting continuous. MSinf estimator, global k=max(1,floor(0.2*n)), ranks, 5 local X-shuffle neighbors, 199 empirical surrogates, global i.i.d. X shuffle if Z is empty, one worker, seeded by the caller's generator.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Mixed | Standalone 1.9–8.8% [4] | △ [4] †<br>56.65% repeat | With screen · Unrated [1]<br>No screen · Standard [4] · Stability untested | 28.7% | -55.0 |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
