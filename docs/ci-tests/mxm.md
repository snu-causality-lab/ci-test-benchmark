# MXM symmetric mixed regressions

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Try this model-based comparison for nominal or ordinal endpoints when the native regressions are credible. Check completion if a nominal variable has many levels.

**Working model or statistic.** Response-type-specific regressions and a two-direction likelihood-ratio merge.

## Evidence from the benchmark

**Strengths.** In the continuous–ordinal dispersion design at n = 240, native Type I error was 5.6% and power was 97.5%, with 240 of 240 complete calls.

**Limitations.** In the continuous–nominal quadratic design at n = 160, MXM had zero rejections on 80 alternatives. On MEHRA at n = 2,000, 18 of 48 PC-Stable searches completed, and the recorded failures include the native multinomial weight cap.

[Ordinal and nominal endpoint contrasts](../../results/typed-mixed/accuracy/README.md) · [MEHRA search completion](../../results/networks/methods.csv) · [Multinomial weight-limit replay](../../results/networks/README.md#a-resource-limit-in-mxm)

**Tuning.** One MEHRA replay succeeded after raising the multinomial weight cap from 1,000 to 5,000. This tested feasibility on one query, and coverage of fitting choices remains limited.

**Small mixed networks.** At n = 100 and 250, MXM MM recovered more true edges than GFCM on SANGIOVESE and MEHRA. On MEHRA, MXM MM rejected 10.6% of completed fixed null queries at both sizes. At n = 2,000 it completed only 18 of 48 searches there. [Recall, null rejection and completion](../../results/networks/by-size/README.md#what-changed-on-these-mixed-networks)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="mxm-mm"></a>

### MXM symmetric mixed regressions

`mxm_mm` · MXM 1.5.5 ci.mm and ordinal.reg sourced from the CRAN archive. Rfast 2.1.5.2, nnet 7.3-21 · Minimum conditioning variables 0.

Native symmetric directional p merge. linear, binomial, multinomial or ordinal fits.

Native Type I error on designed-graph fixed queries was 2.8–7.6% across 20 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 2.5–8.1% [7]<br>Network 3.0–21.6% [30] | × [37]<br>100.00% repeat | **Unstable grade** · With screen · Standard [31] †<br>76.65% repeat<br>9/9 same<br>**No screen · Variable [36]** · Stability untested | 55.7% | +0.6 |
| Continuous | Standalone 2.5% [1] | ○ [1] †<br>56.65% repeat | With screen · Unrated [1]<br>No screen · Unrated [1] | 95.0% | +13.7 |
| Categorical | Standalone 8.1% [1]<br>Network 3.0–7.8% [15] | △ [16] †<br>65.55% repeat | **Passed both checks** · With screen · Standard [15]<br>100.00% repeat<br>3/3 same<br>No screen · Standard [16] · Stability untested | 57.5% | +0.7 |
| Mixed | Standalone 3.8–5.6% [5]<br>Network 4.2–21.6% [15] | × [20]<br>100.00% repeat | **Passed both checks** · With screen · Standard [15]<br>82.70% repeat<br>5/5 same<br>No screen · Standard [19] · Stability untested | 55.5% | +0.0 |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
