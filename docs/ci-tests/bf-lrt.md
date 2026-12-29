# Basis-function likelihood-ratio test (BF-LRT)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Include BF-LRT in a mixed-data comparison when a small nonlinear basis is plausible and you can check native calibration on similar data.

**Working model or statistic.** Gaussian likelihood-ratio reference after basis expansion.

## Evidence from the benchmark

**Strengths.** In the continuous–ordinal dispersion design at n = 240, native power was 90.0% at 3.8% Type I error. On MEHRA at n = 2,000, PC-Stable recovered adjacency F1 of 74.6 out of 100 with 48 of 48 searches complete.

**Limitations.** Native Type I error was 37.5% in the mixed sawtooth design at n = 1,000. Power of 100% there accompanied substantial overrejection with the native reference.

[Ordinal dispersion and sawtooth cases](../../results/typed-mixed/accuracy/metrics.csv) · [MEHRA graph recovery](../../results/networks/methods.csv) · [Basis settings and source paper](../../docs/implementation.md)

**Tuning.** The benchmark fixed the truncation and ridge. The comparison with DG-LRT changes the model and does not isolate either setting.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="bf-lrt-tetrad"></a>

### Basis function LRT, order 2 (Tetrad)

`bf_lrt_tetrad` · Tetrad IndTestBasisFunctionLrtFullSample, JAR from py-tetrad acd876e87223452709516bc9037a04087e92244b · Minimum conditioning variables 0.

Explicit basis truncation 2 and ridge 1e-6. nominal indicators for ordered and unordered factors.

Native Type I error on designed-graph fixed queries was 1.6–7.6% across 10 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 1.2–37.5% [7]<br>Network 1.4–33.3% [15] | × [22]<br>100.00% repeat | **Unstable grade** · With screen · Variable [19] †<br>36.90% repeat<br>2/7 changed<br>No screen · Variable [22] · Stability untested | 50.0% | -0.5 |
| Continuous | Standalone 7.5% [1] | ○ [1] †<br>57.65% repeat | With screen · Unrated [1]<br>No screen · Unrated [1] | 80.0% | -1.2 |
| Categorical | Standalone 8.8% [1] | △ [1] †<br>32.50% repeat | With screen · Unrated [0]<br>No screen · Unrated [1] | — | — |
| Mixed | Standalone 1.2–37.5% [5]<br>Network 1.4–33.3% [15] | × [20]<br>100.00% repeat | **Unstable grade** · With screen · Variable [18] †<br>35.40% repeat<br>2/6 changed<br>No screen · Variable [20] · Stability untested | 49.7% | -0.4 |

**Power by design.** Omitting `healthcare` or `mixed_cont_nominal` changes the overall and mixed grades from Variable to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
