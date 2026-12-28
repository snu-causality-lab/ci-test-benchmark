# BLITZ

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider as a continuous nonlinear comparison when the author R backend is available. Include a sign-changing alternative if that behavior matters to your use case.

**Working model or statistic.** Polynomial residualization and shallow tree features with an LPB4/HBE reference.

## Evidence from the benchmark

**Strengths.** On the directional continuous copula alternative at n = 144, BLITZ reached 62.5% calibrated power at 3.1% attained Type I error. Native Type I error was 5.0% in that scenario.

**Limitations.** Calibrated power was 5.0% under sign switching on the same copula panel, with median warm time about 0.32 s per alternative call. The n = 192 tail-agreement and tail-switch rates were 2.5% and 5.0%.

[Directional, sign-switch and tail estimates](../../results/extension-accuracy/accuracy/metrics.csv) · [Fresh-worker resource profiles](../../results/extension-cost/cost/metrics.csv) · [Pinned author implementation](../../docs/implementation.md#what-the-packages-run)

**Tuning.** The benchmark runs the pinned author configuration without an external tree or residualization sweep.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="blitz-author"></a>

### BLITZ (author)

`blitz_author` · embedded R BLITZ==0.1.0 at cc72285b1cc8d5581ae9e5faacf8cbcf1edc626c · Minimum conditioning variables 0.

author defaults: degree-two ridge polynomial with interactions, asinh and Swish features, depth cap 100 and one tree per transformed residual, OOB node-size grid (5, 10, 15, 20, 40, 80), supplied seed, LPB4 null with author HBE fallback. Unconditional centering with empty Z or after all constant Z columns are dropped.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [2] †<br>61.70% repeat | 5.0–6.9% | Standard [4] †<br>61.50% repeat<br>1/2 changed | 5.0% | -5.0 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Weak.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
