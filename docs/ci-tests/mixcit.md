# MixCIT analytic reference

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for a mixed query with a continuous X or Z and enough observations in each nominal stratum to estimate local fits. Treat these results as specific to the benchmark's analytic reference.

**Working model or statistic.** Local polynomial fits with exact nominal matching and an analytic overlap-variance reference.

## Evidence from the benchmark

**Strengths.** In the n = 1,000 sawtooth scenario all 240 calls completed. Independent null calibration gave 5.6% attained Type I error and 100% power on the direct alternative.

**Limitations.** In the typed rare-category design at n = 256, 172 of 240 evaluation calls completed. Native Type I error was 13.2% among valid null calls and power was 44.8% among valid alternative calls.

[Sawtooth native and calibrated results, including completion](../../results/typed-mixed/accuracy/metrics.csv) · [Rare conditioning categories](../../results/typed-mixed/accuracy/README.md#rare-categories-in-z) · [Analytic reference and paper implementation differences](../../docs/implementation.md#typed-numerical-nominal-and-ordinal-queries)

**Tuning.** The typed benchmark evaluates the fixed Section 4.2 analytic reference with its neighborhood and polynomial rules.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="mixcit-analytic"></a>

### MixCIT analytic (Section 4.2 reference)

`mixcit_analytic` · NumPy/SciPy reference to Gao, Gan and Ghosal, arXiv:2607.12830v1 Eqs. 3 and 22–24 · Minimum conditioning variables 0.

Local polynomial intercepts, k=floor(n^0.4) capped by stratum size. p=ceil(D_fine/2), exact nominal matching, median RBF or equality Y Gram, overlap constant 2 and one-sided normal p-value. Requires continuous X or Z.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Mixed | × [2]<br>93.90% repeat | 0.0–16.9% | — [1] | 100.0% | +0.0 |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
