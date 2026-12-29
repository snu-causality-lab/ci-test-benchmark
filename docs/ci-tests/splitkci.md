# SplitKCI

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider for continuous triples with nonempty Z when evaluating sample-split kernel methods. Allow enough rows for the nuisance folds and verify native Type I error for the target conditioning dimension.

**Working model or statistic.** Sample-split kernel conditional mean embeddings and a wild-bootstrap reference.

## Evidence from the benchmark

**Strengths.** The 199-draw configuration completed all 800 short copula holdout evaluation calls across the null and two alternatives. Median warm time on its sign-switch alternative was 8.3 ms.

**Limitations.** The 199-draw configuration rejected 17.5% of short copula nulls and all 400 wide copula nulls at nominal 5%. Its independently calibrated sign-switch power was 16.5% in the short case and 0.0% in the wide case, where the calibrated rule also rejected no evaluation nulls.

[Frozen short and wide copula holdout values](../../results/holdout-frozen/summary/metrics.csv) · [SplitKCI resolution study design](../../suites/splitkci-resolution.json) · [Fixed-split implementation checks](../../docs/implementation.md)

**Tuning.** The resolution manifest varies the wild-draw count within the fixed-half-split configuration. The public holdout table reports the 199-draw arm.

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`splitkci_fixed`](#splitkci-fixed) · [`splitkci_fixed_1999`](#splitkci-fixed-1999)

<a name="splitkci-fixed"></a>

### SplitKCI fixed holdout

`splitkci_fixed` · NumPy/SciPy fixed-holdout implementation of Pogodin et al. (arXiv:2402.13196v2) · Minimum conditioning variables 1.

Random fixed half holdout with two equal training folds, both endpoint CMEs split, author Gaussian precision grid and LOO ridge search in each fold, unbiased statistic, inclusive add-one Rademacher wild bootstrap with 199 draws, no auxiliary data. The conditioning statistic uses the precision of the first Y fit.

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 10.8–100.0% [4] | × [4]<br>100.00% repeat | **Unstable grade** · With screen · Weak [4] †<br>41.90% repeat<br>1/2 changed<br>**No screen · Standard [8]** · Stability untested | 7.8% | -12.9 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Weak to Standard.

<a name="splitkci-fixed-1999"></a>

### SplitKCI fixed holdout with 1999 wild draws

`splitkci_fixed_1999` · NumPy/SciPy fixed-holdout implementation of Pogodin et al. (arXiv:2402.13196v2) · Minimum conditioning variables 1.

Random fixed half holdout with two equal training folds, both endpoint CMEs split, author Gaussian precision grid and LOO ridge search in each fold, unbiased statistic, inclusive add-one Rademacher wild bootstrap with 1999 draws, no auxiliary data. The conditioning statistic uses the precision of the first Y fit.

The rating sources have no comparable rows for this configuration.

The [resolution suite manifest](../../suites/splitkci-resolution.json) records the larger wild-bootstrap budget.
