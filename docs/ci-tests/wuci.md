# Weighted U-statistic CI (wUCI)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Include this test for categorical X, Y and Z when a fixed-margin reference within exact strata is suitable. Check sparse cases separately as the conditioning support grows.

**Working model or statistic.** Fixed-margin resampling of weighted categorical U-statistics.

## Evidence from the benchmark

**Strengths.** In the dense binary case at n = 320, native Type I error was 3.1% and power was 96.2%. All 240 calls completed.

**Limitations.** With seven binary conditioners at the same sample size, Type I error was 6.2% and power fell to 9 of 80 alternatives. A pinned-package fixture also records a floating-point tie that changes under a relabeling.

[Dense and sparse categorical results](../../results/extension-categorical/accuracy/README.md) · [Fixed-margin implementation check and numerical tie](../../docs/implementation.md)

**Tuning.** The benchmark used the pinned author's weighted test and one fixed-margin resampling budget.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="wuci-author"></a>

### Weighted U-statistic CI (wUCI)

`wuci_author` · embedded R UCI==0.1.0 at 8a2d43faa36628fa93c2d31119735b41a1a13780 · Minimum conditioning variables 0.

author UCI(weight=TRUE), observed endpoint support sizes, joint categorical Z strata, 199 fixed-margin Monte Carlo tables, inclusive add-one p-value.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Categorical | Standalone 3.1–6.2% [2] | ○ [2] †<br>59.10% repeat | With screen · Unrated [0]<br>No screen · Unrated [0] | — | — |

**Measured time and memory.** [Corrected categorical fresh-worker trials](../../results/extension-categorical/cost/metrics.csv)
