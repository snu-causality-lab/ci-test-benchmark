# Weighted U-statistic CI (wUCI)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Include this test for categorical X, Y and Z when a fixed-margin reference within exact strata is suitable. Check sparse cases separately as the conditioning support grows.

**Working model or statistic.** Fixed-margin resampling of weighted categorical U-statistics.

## Evidence from the benchmark

**Strengths.** In the dense binary case at n = 320, native Type I error was 3.1% and power was 96.2%. All 240 calls completed.

**Limitations.** With seven binary conditioners at the same sample size, Type I error was 6.2% and power fell to 9 of 80 alternatives. A pinned-package fixture also records a floating-point tie that changes under a relabeling.

[Dense and sparse categorical results](../../results/extension-categorical/accuracy/README.md) · [Fixed-margin implementation check and numerical tie](../../docs/implementation.md)

**Tuning.** The benchmark used the pinned author's weighted test and one fixed-margin resampling budget.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

The percentage beside a rating shows how often it repeated in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection. [Design counts, changes and unrated samples](../../results/rating-stability/README.md)

<a name="wuci-author"></a>

### Weighted U-statistic CI (wUCI)

`wuci_author` · embedded R UCI==0.1.0 at 8a2d43faa36628fa93c2d31119735b41a1a13780 · Minimum conditioning variables 0.

author UCI(weight=TRUE), observed endpoint support sizes, joint categorical Z strata, 199 fixed-margin Monte Carlo tables, inclusive add-one p-value.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Categorical | ○ [2] †<br>59.10% repeat | 3.1–6.2% | — | — | — |

**Measured time and memory.** [Corrected categorical fresh-worker trials](../../results/extension-categorical/cost/metrics.csv)
