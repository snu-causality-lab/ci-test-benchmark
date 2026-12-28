# Self-Discrepancy Conditional Independence Test (SDCIT)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a continuous kernel matching comparison with nonempty Z if the optional Blossom V dependency is available for your use. The measured configuration requires at least eight rows and n divisible by four.

**Working model or statistic.** Kernel self-discrepancy, with conditioning-based matching and permutation-error adjustment.

## Evidence from the benchmark

**Strengths.** The author configuration had 3.25% native Type I error on the n = 144 short copula and 4.0% on the n = 192 short tail design. Short-copula sign-switch power was 42.0% after independent null calibration at 3.5% attained Type I error.

**Limitations.** On the n = 288 wide copula, native Type I error was 61.0%, and the independent reference rank yielded zero rejections on evaluation nulls and either alternative. Median warm sign-switch time in that case was 1.26 s.

[Short and wide copula and tail holdout values](../../results/holdout-frozen/summary/metrics.csv) · [Adapter requirements](../../ci_benchmark/sdcit_adapter.py) · [Optional installation and Blossom V terms](../../docs/reproduction.md#install-the-recorded-backends)

**Tuning.** The benchmark accuracy runs keep the author median-kernel settings and the null-draw count fixed.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="sdcit-author"></a>

### SDCIT author implementation (2026 correction revision)

`sdcit_author` · author SDCIT==2.0.0 at a4c990d2976653a3815ee6da3e5e2f3c2931ab0c with Blossom V 2.05 · Minimum conditioning variables 1.

native c_SDCIT, author RBF median heuristic on X, Y and Z, conditioning distance induced by the Z kernel, permutation-error adjustment, seeded shuffle, 1000 half-sample null draws, one thread, tie-inclusive finite Monte Carlo p-value. Requires nonempty Z and n >= 8 divisible by 4.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [5]<br>100.00% repeat | 3.2–61.0% | Standard [8] †<br>53.00% repeat<br>1/2 changed | 11.9% | +2.8 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Weak.
