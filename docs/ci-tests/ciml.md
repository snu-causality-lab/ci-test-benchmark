# CIml

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider it as a prediction-based comparison for continuous or mixed inputs when a costly model-selection procedure is feasible. Check native Type I error and the alternatives resembling your application.

**Working model or statistic.** Cross-validated machine-learning predictions with prediction swaps and directional p-value combination.

## Evidence from the benchmark

**Strengths.** On the extension continuous–binary design at n = 160, the graded alternative had 65.0% power after independent null calibration, with an attained Type I error of 7.5%. All 320 evaluation calls completed across the null and both alternatives.

**Limitations.** In the same design, calibrated power was 5.0% for the symmetric alternative, and median warm runtime on the null was 54.93 seconds per call. Native Type I error on the extension copula at n = 144 was 1.25%.

[Extension accuracy and warm per-call timing](../../results/extension-accuracy/accuracy/metrics.csv) · [Native symmetry and p-value merging](../../docs/implementation.md#what-the-packages-run) · [Measured fresh-worker cost](../../results/extension-cost/cost/README.md)

**Tuning.** The benchmark uses the pinned symmetric procedure and does not sweep the model grid, fold count, or swap count.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="ciml-author"></a>

### CIml symmetric (author)

`ciml_author` · CIml author source at ba122c170cad21b097e1f8695dc4231beea04cc7 + xgboost-cpu==3.1.3 · Minimum conditioning variables 0.

Author CIml_sym, default model and preprocessing grid and 1,000 prediction swaps. Ten folds through n=1,000 and five thereafter, native categorical type inference, both endpoint directions with the authors' p-value combination. One joblib worker, one XGBoost thread, and seeded NumPy legacy RNG.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 1.2–8.1% [3] | △ [3] †<br>75.90% repeat | **Unstable grade** · With screen · Standard [4] †<br>62.30% repeat<br>1/2 changed<br>**No screen · Variable [6]** · Stability untested | 5.6% | +1.2 |
| Continuous | Standalone 1.2% [2] | △ [2]<br>98.45% repeat | **Unstable grade** · With screen · Standard [2] †<br>62.75% repeat<br>1/1 unrated<br>No screen · Standard [4] · Stability untested | 4.4% | +1.2 |
| Mixed | Standalone 8.1% [1] | △ [1] †<br>29.40% repeat | **Unstable grade** · With screen · Strong [2] †<br>13.25% repeat<br>1/1 unrated<br>**No screen · Standard [2]** · Stability untested | 35.0% | +10.3 |

**Power by design.** Omitting `tail_coupling` changes the overall grade from Standard to Strong. Omitting `tail_coupling` leaves too few comparisons to assign the continuous grade. Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
