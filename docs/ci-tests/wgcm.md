# Weighted generalised covariance measure (WGCM)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Consider WGCM for continuous endpoints and smooth additive conditional means when the residual association may switch sign with the covariates.

**Working model or statistic.** Weighted cross-moments after GAM conditional mean fits.

## Evidence from the benchmark

**Strengths.** WGCM had 93.5% calibrated power for the sign-switching copula at n = 144 with two conditioners and 100.0% at n = 288 with seven.

**Limitations.** Calibrated power on the four tail-dependence alternatives ranged from 3.0% to 5.0%. The measured configuration requires nonempty continuous Z.

[Holdout rejection rates and runtime](../../results/holdout-frozen/summary/metrics.csv) · [Holdout designs and sample sizes](../../suites/holdout-frozen.json) · [WGCM method and source paper](../../docs/journal-methods.md)

**Tuning.** The benchmark used the authors' fixed weights and one nuisance-fitting configuration.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

<a name="wgcm-gam-author"></a>

### WGCM fixed weights with GAM nuisance fits

`wgcm_gam_author` · embedded R weightedGCM==0.1.2 via rpy2-rinterface==3.6.7 + rpy2-robjects==3.6.6 · Minimum conditioning variables 1.

authors' wgcm.fix, mgcv GAM conditional means, 7 sign weights per conditioning coordinate plus the constant weight, 499 null simulations. Requires at least one continuous conditioning variable.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | △ [5] †<br>69.10% repeat | 3.8–7.8% | Standard [10] †<br>72.30% repeat<br>1/2 changed | 78.8% | +5.4 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Strong.
