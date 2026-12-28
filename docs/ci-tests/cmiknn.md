# CMIknn

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider this continuous-data comparison when nearby observations in Z are informative and you want to test dependence beyond residual covariance. Check the Type I error for a similar conditioning dimension before interpreting power.

**Working model or statistic.** Rank-based nearest-neighbor conditional mutual information with local permutations.

## Evidence from the benchmark

**Strengths.** For the short tail-coupling holdout at n = 192, tail-agreement power was 15.5% with 6.25% Type I error after calibration on independent nulls. All 800 evaluation calls completed across the null and both alternatives.

**Limitations.** In the short copula holdout at n = 144, native Type I error was 10.5%, and directional power was 0.5% both at the native cutoff and after independent null calibration. On the extension tail design at n = 192, median warm null-call time was 1.39 seconds.

[Holdout Type I error, power, and completion](../../results/holdout-frozen/summary/metrics.csv) · [Extension tail comparison and timing data](../../results/extension-accuracy/accuracy/README.md#continuous-tail-dependence)

**Tuning.** The benchmark uses one Tigramite configuration and does not vary the estimation or shuffle neighborhood size.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="cmiknn-tigramite"></a>

### CMIknn with local permutation

`cmiknn_tigramite` · tigramite==5.2.10.1 + numba==0.63.1 · Minimum conditioning variables 0.

rank transform, k=max(1,floor(0.2*n)), Chebyshev distance, 5 neighbors for local X permutation, 199 empirical surrogates, global i.i.d. X permutation when Z is empty, one cKDTree worker, a uint32-range integer seed drawn from the supplied NumPy generator.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [3]<br>85.40% repeat | 8.5–10.5% | Standard [6] †<br>45.90% repeat<br>1/2 changed | 6.2% | -1.2 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Weak.
