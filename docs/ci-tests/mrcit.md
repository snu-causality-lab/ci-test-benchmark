# Mixed Randomized Conditional Independence Test (MRCIT)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for mixed endpoint and conditioning types when you can check calibration on a similar data-generating model. Give special attention to nominal shifts in Z.

**Working model or statistic.** Fourier-feature residualization with native biweight preprocessing, one-hot encoding, and LPB4/HBE.

## Evidence from the benchmark

**Strengths.** On the typed continuous–nominal quadratic alternative at n = 160, native Type I error was 4.4%, power was 32.5%, and all 240 calls completed. On the nominal–nominal typed alternative at n = 192, native power was 82.5% at 5.6% Type I error.

**Limitations.** In the n = 1,000 sawtooth comparison, introducing the nominal shift with the quadratic coefficient still zero raised native null rejections from 13 of 160 to 157 of 160. Both terms active yielded 160 of 160.

[Typed metrics and completion](../../results/typed-mixed/accuracy/metrics.csv) · [Paired sawtooth null comparison](../../results/mixed-replay/README.md#paired-sawtooth-comparison) · [Typed adapter and pinned implementation](../../docs/implementation.md#typed-numerical-nominal-and-ordinal-queries)

**Tuning.** The sawtooth experiment varied the data generator while keeping the tested implementation settings fixed.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="mrcit-author"></a>

### MRCIT (author)

`mrcit_author` · HCM author Python source 0cc3a72af3db5a5280fc7ca60bea97acd338c387, R momentchi2 0.1.5 · Minimum conditioning variables 0.

Fresh test per query, 100 Z and 10 XY Fourier features, no downsampling, LPB4/HBE, native one-hot and biweight preprocessing.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | △ [1] †<br>33.60% repeat | 8.8% | — [1] | 81.2% | +0.0 |
| Categorical | △ [1] †<br>31.75% repeat | 8.1% | — [1] | 92.5% | +0.0 |
| Mixed | × [5]<br>100.00% repeat | 3.8–100.0% | Weak [3] †<br>20.50% repeat<br>1/2 changed<br>1/2 unrated | 33.8% | -16.2 |

**Power by design.** Omitting `mixed_cont_nominal` leaves too few comparisons to assign the mixed grade. Omitting `mixed_cont_ordinal` changes the mixed grade from Weak to Standard.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
