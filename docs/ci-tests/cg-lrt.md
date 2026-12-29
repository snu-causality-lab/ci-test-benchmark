# Conditional Gaussian likelihood-ratio test (micd)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a model-based comparison when Gaussian continuous variables within categorical strata are plausible. The measured adapter uses continuous X, binary Y and alternating continuous and binary Z.

**Working model or statistic.** Conditional Gaussian likelihood ratio with chi-square reference.

## Evidence from the benchmark

**Strengths.** In the continuous–binary extension with five conditioners at n = 160, all 320 evaluation calls completed, and the median null call took about 17 ms in a reusable worker.

**Limitations.** Native Type I error was 13.8% in that case. Independent calibration gave 7.5% Type I error with 18.8% power for the graded alternative and 13.8% for the symmetric alternative.

[Continuous–binary accuracy and runtime](../../results/extension-accuracy/accuracy/metrics.csv) · [Extension design](../../suites/extension-frozen.json) · [Native small-stratum rule](../../docs/implementation.md)

**Tuning.** The adapter fixes the native reference and small-stratum rule. The measured comparison does not vary the covariance estimator.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="cg-lrt-micd"></a>

### Conditional Gaussian LRT (micd)

`cg_lrt_micd` · embedded R micd==1.1.2 · Minimum conditioning variables 0.

micd::mixCItest, conditional Gaussian likelihood ratio and native chi-square reference. For small strata, micd uses the continuous covariance across all rows, with a Gaussian contribution of zero if its factorization fails. Continuous X, binary Y and alternating continuous/binary Z starting continuous.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Mixed | Standalone 13.8% [1] | × [1] †<br>93.70% repeat | **Unstable grade** · With screen · Standard [2] †<br>17.55% repeat<br>1/1 unrated<br>No screen · Standard [2] · Stability untested | 16.2% | -8.4 |

**Power by design.** Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
