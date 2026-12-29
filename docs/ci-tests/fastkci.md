# FastKCI

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider the recorded implementation if dense KCI memory is the bottleneck. Compare its timing and calibration at the intended sample size and partition settings.

**Working model or statistic.** Partitioned kernel computations with a spectral reference in the measured causal-learn port.

## Evidence from the benchmark

**Implementation.** These results apply to causal-learn 0.1.4.8. It uses unnormalized within-partition traces and averages the spectral draws elementwise. [Section 4 of the manuscript](../../docs/implementation.md#what-the-packages-run) specifies a normalized trace and a mixture CDF. The benchmark did not evaluate that version.

**Strengths.** On five cold null calls at n = 1,536, measured FastKCI used 155.5 MiB median peak RSS compared with 317.0 MiB for dense causal-learn RBF KCI.

**Limitations.** On the same calls, FastKCI took 10.03 s median wall time and dense causal-learn RBF KCI took 5.41 s. On the n = 144 sign-switch alternative, FastKCI had 12.5% calibrated power at 6.2% attained Type I error.

[Single-CPU scaling and memory](../../results/extension-cost/cost/README.md) · [Independent-null calibrated sign-switch results](../../results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Measured port and manuscript differences](../../docs/implementation.md#what-the-packages-run)

**Tuning.** The benchmark profile uses the causal-learn 0.1.4.8 partition defaults throughout.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="fastkci-author"></a>

### FastKCI (causal-learn 0.1.4.8)

`fastkci_author` · causal-learn==0.1.4.8 + joblib==1.3.2 · Minimum conditioning variables 0.

The port uses 10 mixture components, 8 partition draws, Dirichlet concentration 500 per component, empirical Gaussian widths, conditioning ridge 0.001, 5000 spectral null draws with a strict upper-tail count, no GP width tuning, and GP likelihoods for partition weights. Conditional blocks below six rows are skipped by the package. Empty Z uses FastKCI_UInd. The adapter sequences joblib tasks on one thread and supplies a legacy NumPy seed.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 19.4–32.5% [2] | × [2]<br>100.00% repeat | **Unstable grade** · With screen · Weak [2] †<br>41.70% repeat<br>1/1 unrated<br>**No screen · Standard [4]** · Stability untested | 13.1% | -38.7 |

**Power by design.** Omitting `gaussian_copula` leaves too few comparisons to assign the continuous grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)
