# Basis-function likelihood-ratio test (BF-LRT)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Include BF-LRT in a mixed-data comparison when a small nonlinear basis is plausible and you can check native calibration on similar data.

**Working model or statistic.** Gaussian likelihood-ratio reference after basis expansion.

## Evidence from the benchmark

**Strengths.** In the continuous–ordinal dispersion design at n = 240, native power was 90.0% at 3.8% Type I error. On MEHRA at n = 2,000, PC-Stable recovered adjacency F1 of 74.6 out of 100 with 48 of 48 searches complete.

**Limitations.** Native Type I error was 37.5% in the mixed sawtooth design at n = 1,000. Power of 100% there accompanied substantial overrejection with the native reference.

[Ordinal dispersion and sawtooth cases](../../results/typed-mixed/accuracy/metrics.csv) · [MEHRA graph recovery](../../results/networks/methods.csv) · [Basis settings and source paper](../../docs/implementation.md)

**Tuning.** The benchmark fixed the truncation and ridge. The comparison with DG-LRT changes the model and does not isolate either setting.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

For external networks, the power summaries below use [inclusive ranks](network-ranks.csv). The [sensitivity table](power-by-rule.csv) compares grades and coverage with the original fractional boundary. [How ties affect eligibility](../../results/networks/rank-calibration/README.md)

<a name="bf-lrt-tetrad"></a>

### Basis function LRT, order 2 (Tetrad)

`bf_lrt_tetrad` · Tetrad IndTestBasisFunctionLrtFullSample, JAR from py-tetrad acd876e87223452709516bc9037a04087e92244b · Minimum conditioning variables 0.

Explicit basis truncation 2 and ridge 1e-6. nominal indicators for ordered and unordered factors.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [1] †<br>57.65% repeat | 7.5% | — [1] | 80.0% | -1.2 |
| Categorical | △ [1] †<br>32.50% repeat | 8.8% | — | — | — |
| Mixed | × [20]<br>100.00% repeat | 1.2–37.5% | Variable [18] †<br>35.40% repeat<br>2/6 changed | 49.7% | -0.4 |

**Power by design.** Omitting `healthcare` or `mixed_cont_nominal` changes the overall and mixed grades from Variable to Standard.

Native Type I error on designed-graph fixed queries was 1.6–7.6% across 10 settings. [See graph recovery and warm search costs](../../results/discovery/recovery.csv).

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv) · [External warm query and search phases](../../results/networks/methods.csv)
