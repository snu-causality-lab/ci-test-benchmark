# Conditional distance covariance

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use this comparison for continuous queries with nonempty Z when kernel smoothing in the conditioning space is plausible and all-pairs computation is affordable.

**Working model or statistic.** Distance-covariance V-statistic with kernel smoothing in continuous Z and a local bootstrap.

## Evidence from the benchmark

**Strengths.** In the extension copula at n = 144 with two conditioning variables, native Type I error was 5.6%. The sign-switch alternative had 31.2% power at the native cutoff and after independent null calibration.

**Limitations.** In the extension tail design at n = 192 with three conditioning variables, native Type I error was 18.1%. Independent calibration yielded 1.25% evaluation Type I error, 2.5% tail-agreement power and 0% tail-switch power. The warm median null call took 12.06 seconds.

[Copula and tail rates and timing](../../results/extension-accuracy/accuracy/metrics.csv) · [Pinned V-statistic and bootstrap](../../docs/implementation.md#what-the-packages-run) · [Extension sample sizes and conditioning dimensions](../../suites/extension-frozen.json)

**Tuning.** The extension varies the generating design and Z dimension with the native bandwidth rule in place, so it does not isolate bandwidth sensitivity.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="cdcsis-author"></a>

### Conditional distance covariance

`cdcsis_author` · embedded R cdcsis==2.0.5 · Minimum conditioning variables 1.

cdcov.test package V-statistic with 99 local bootstrap draws and a Gaussian conditioning kernel. Uses the package bandwidth (bw.nrd0 as the kernel variance for d=1, diag(ks::Hpi.diag) for d=2 or 3, coordinate-wise bw.nrd for d>=4). Euclidean distances, serial native bootstrap, inclusive add-one p-value.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 5.6–18.1% [2] | × [2]<br>99.95% repeat | **Unstable grade** · With screen · Weak [2] †<br>33.10% repeat<br>1/1 unrated<br>**No screen · Variable [4]** · Stability untested | 25.6% | -26.2 |

**Power by design.** Omitting `gaussian_copula` leaves too few comparisons to assign the continuous grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
