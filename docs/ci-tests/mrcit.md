# Mixed Randomized Conditional Independence Test (MRCIT)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for mixed endpoint and conditioning types when you can check calibration on a similar data-generating model. Give special attention to nominal shifts in Z.

**Working model or statistic.** Fourier-feature residualization with native biweight preprocessing, one-hot encoding, and LPB4/HBE.

## Evidence from the benchmark

**Strengths.** On the typed continuous–nominal quadratic alternative at n = 160, native Type I error was 4.4%, power was 32.5%, and all 240 calls completed. On the nominal–nominal typed alternative at n = 192, native power was 82.5% at 5.6% Type I error.

**Limitations.** In the n = 1,000 sawtooth comparison, introducing the nominal shift with the quadratic coefficient still zero raised native null rejections from 13 of 160 to 157 of 160. Both terms active yielded 160 of 160.

[Typed metrics and completion](../../results/typed-mixed/accuracy/metrics.csv) · [Paired sawtooth null comparison](../../results/mixed-replay/README.md#paired-sawtooth-comparison) · [Typed adapter and pinned implementation](../../docs/implementation.md#typed-numerical-nominal-and-ordinal-queries)

**Tuning.** The sawtooth experiment varied the data generator while keeping the tested implementation settings fixed.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="mrcit-author"></a>

### MRCIT (author)

`mrcit_author` · HCM author Python source 0cc3a72af3db5a5280fc7ca60bea97acd338c387, R momentchi2 0.1.5 · Minimum conditioning variables 0.

Fresh test per query, 100 Z and 10 XY Fourier features, no downsampling, LPB4/HBE, native one-hot and biweight preprocessing.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 3.8–100.0% [7] | × [7]<br>100.00% repeat | **Unstable grade** · With screen · Standard [5] †<br>60.50% repeat<br>4/4 same<br>**No screen · Variable [7]** · Stability untested | 81.2% | +0.0 |
| Continuous | Standalone 8.8% [1] | △ [1] †<br>33.60% repeat | With screen · Unrated [1]<br>No screen · Unrated [1] | 81.2% | +0.0 |
| Categorical | Standalone 8.1% [1] | △ [1] †<br>31.75% repeat | With screen · Unrated [1]<br>No screen · Unrated [1] | 92.5% | +0.0 |
| Mixed | Standalone 3.8–100.0% [5] | × [5]<br>100.00% repeat | **Unstable grade** · With screen · Weak [3] †<br>20.50% repeat<br>1/2 changed<br>1/2 unrated<br>**No screen · Variable [5]** · Stability untested | 33.8% | -16.2 |

**Power by design.** Omitting `mixed_cont_nominal` leaves too few comparisons to assign the mixed grade. Omitting `mixed_cont_ordinal` changes the mixed grade from Weak to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
