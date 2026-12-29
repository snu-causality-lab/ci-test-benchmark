# Fisher Z

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Start here for continuous data when joint Gaussianity is plausible and you need a fast sensitivity-analysis baseline for graph search.

**Working model or statistic.** Partial correlation under joint Gaussianity.

## Evidence from the benchmark

**Strengths.** In the continuous Gaussian control at n = 200, native Type I error was 2.5%, power was 95.0%, and all 240 calls completed.

**Limitations.** On the monotone-transformed continuous discovery design at n = 2,000, Type I error reached 30.4% on the fixed CI queries. Calibrated power for the sign-changing copula at n = 144 was 8.8%.

[Gaussian control](../../results/typed-mixed/accuracy/README.md#continuous-gaussian) · [Monotone-transformed discovery results](../../results/discovery/recovery.csv) · [Sign-changing copula](../../results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association)

**Tuning.** The registered test fits OLS with an intercept and has no bandwidth, feature count, or resampling budget to choose.

**Linear adjustment.** With all 100 covariates, Fisher Z rejected 5.40% of null draws in each of two linear Gaussian designs and 27.25% with curved means. The [paired sign change](../../results/kci-controls/README.md) also compares adjustment for the two known causes and no adjustment. These results are separate from the ratings.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Network rates include order 0 where available. For nonempty conditioning sets, compare [orders 1–2](README.md#compare-configurations) with [marginally d-connected pairs](../../results/networks/adjustment/README.md). Network power summaries use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="fisher-z"></a>

### Fisher Z partial correlation

`fisher_z` · NumPy/SciPy · Minimum conditioning variables 0.

OLS on Z with intercept, normal-reference Fisher transform under joint Gaussianity.

**Native Type I error in separate follow-ups.** [Shared parent 18.20–93.40%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Original shared panel with 240 nulls per setting.** Native Type I error was [6.7–100.0% across 12 continuous settings](README.md#continuous-inputs). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 4.90–5.40% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-dimensions/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 5.05% | 4.90% | 5.15% | 4.95% | 5.40% |
| Reinforcement | 5.05% | 4.90% | 5.15% | 4.95% | 5.40% |

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

Native Type I error on designed-graph fixed queries was 2.0–30.4% across 30 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 2.5–7.2% [7]<br>Network 4.0–6.9% [15] | ○ [22] †<br>7.75% repeat | **Unstable grade** · With screen · Variable [26]<br>91.85% repeat<br>1/6 changed<br>No screen · Variable [28] · Stability untested | 31.7% | +1.4 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Variable to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
