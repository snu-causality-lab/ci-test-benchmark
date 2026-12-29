# Degenerate Gaussian likelihood-ratio test (DG-LRT)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a fast model-based comparison for mixed or categorical discovery. Check whether the Gaussian reference controls Type I error for the indicators and continuous covariates in your setting.

**Working model or statistic.** Gaussian likelihood ratios on numeric and indicator columns.

## Evidence from the benchmark

**Strengths.** In the mixed sawtooth design at n = 1,000, native Type I error was 4.4% and all 80 direct-dependence alternatives were detected. At n = 500 on ALARM, adjacency F1 was 95.4 out of 100 with every search complete.

**Limitations.** On HEALTHCARE at n = 500, Type I error on fixed CI queries was 21.4%. On the continuous–nominal quadratic design at n = 160, only 1 of 80 alternatives was rejected with native p-values.

[Mixed sawtooth, quadratic and Gaussian controls](../../results/typed-mixed/accuracy/README.md) · [ALARM and HEALTHCARE per-method results](../../results/networks/methods.csv) · [Tetrad adapter and primary references](../../docs/implementation.md)

**Tuning.** The registered comparison uses Tetrad's native likelihood-ratio test without a fitted kernel, resamples, or basis truncation.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="dg-lrt-tetrad"></a>

### Degenerate Gaussian LRT (Tetrad)

`dg_lrt_tetrad` · Tetrad IndTestDegenerateGaussianLrt, JAR from py-tetrad acd876e87223452709516bc9037a04087e92244b · Minimum conditioning variables 0.

Tetrad default Gaussian likelihood-ratio reference with categorical indicator columns.

**Native Type I error in separate follow-ups.** [Binary signs 5.05–5.75%](../../results/binary-sign/README.md) [2]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Original shared panel with 240 nulls per setting.** Native Type I error was [3.8–4.2% across 2 categorical settings](README.md#categorical-inputs) and [6.7% across 3 mixed settings](README.md#mixed-covariates). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

Native Type I error on designed-graph fixed queries was 1.4–7.8% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 3.1–8.8% [7]<br>Network 1.4–22.9% [30] | × [37]<br>100.00% repeat | **Unstable grade** · With screen · Variable [34]<br>85.60% repeat<br>1/10 changed<br>No screen · Variable [37] · Stability untested | 57.3% | +0.0 |
| Continuous | Standalone 3.8% [1] | ○ [1] †<br>84.70% repeat | With screen · Unrated [1]<br>No screen · Unrated [1] | 95.0% | +13.7 |
| Categorical | Standalone 8.8% [1]<br>Network 1.9–5.9% [15] | △ [16] †<br>65.55% repeat | **Passed both checks** · With screen · Standard [15]<br>100.00% repeat<br>3/3 same<br>No screen · Standard [16] · Stability untested | 59.9% | +0.5 |
| Mixed | Standalone 3.1–5.0% [5]<br>Network 1.4–22.9% [15] | × [20]<br>100.00% repeat | **Unstable grade** · With screen · Variable [18]<br>85.60% repeat<br>2/6 changed<br>No screen · Variable [20] · Stability untested | 50.0% | +0.0 |

**Power by design.** Omitting `mehra` changes the overall grade from Variable to Standard. Omitting `healthcare` or `mehra` changes the mixed grade from Variable to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
