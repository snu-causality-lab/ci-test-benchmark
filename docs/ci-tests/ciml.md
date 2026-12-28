# CIml

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider it as a prediction-based comparison for continuous or mixed inputs when a costly model-selection procedure is feasible. Check native Type I error and the alternatives resembling your application.

**Working model or statistic.** Cross-validated machine-learning predictions with prediction swaps and directional p-value combination.

## Evidence from the benchmark

**Strengths.** On the extension continuous–binary design at n = 160, the graded alternative had 65.0% power after independent null calibration, with an attained Type I error of 7.5%. All 320 evaluation calls completed across the null and both alternatives.

**Limitations.** In the same design, calibrated power was 5.0% for the symmetric alternative, and median warm runtime on the null was 54.93 seconds per call. Native Type I error on the extension copula at n = 144 was 1.25%.

[Extension accuracy and warm per-call timing](../../results/extension-accuracy/accuracy/metrics.csv) · [Native symmetry and p-value merging](../../docs/implementation.md#what-the-packages-run) · [Measured fresh-worker cost](../../results/extension-cost/cost/README.md)

**Tuning.** The benchmark uses the pinned symmetric procedure and does not sweep the model grid, fold count, or swap count.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="ciml-author"></a>

### CIml symmetric (author)

`ciml_author` · CIml author source at ba122c170cad21b097e1f8695dc4231beea04cc7 + xgboost-cpu==3.1.3 · Minimum conditioning variables 0.

Author CIml_sym, default model and preprocessing grid and 1,000 prediction swaps. Ten folds through n=1,000 and five thereafter, native categorical type inference, both endpoint directions with the authors' p-value combination. One joblib worker, one XGBoost thread, and seeded NumPy legacy RNG.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | △ [2]<br>98.45% repeat | 1.2% | Standard [2] †<br>62.75% repeat<br>1/1 unrated | 4.4% | +1.2 |
| Mixed | △ [1] †<br>29.40% repeat | 8.1% | Strong [2] †<br>13.25% repeat<br>1/1 unrated | 35.0% | +10.3 |

**Power by design.** Omitting `tail_coupling` changes the overall grade from Standard to Strong. Omitting `tail_coupling` leaves too few comparisons to assign the continuous grade. Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
