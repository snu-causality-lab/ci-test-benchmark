# Kernel Conditional Independence (KCI)

[Native Type I error on shared data](README.md#native-type-i-error-on-shared-data) · [Compare all configurations](README.md#compare-configurations) · [Historical power grades](README.md#historical-power-grades) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a kernel comparison when nonlinear conditional dependence is plausible and dense Gram matrices are affordable. For categorical columns, compare the RBF × equality configuration on a matched typed case.

**Working model or statistic.** Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns.

## Evidence from the benchmark

**Strengths.** On sign-changing association at n = 144, empirical causal-learn 0.1.4.8 KCI reached 78.8% calibrated power at 4.4% attained Type I error. On the typed ordinal-response alternative at n = 240, dense RBF × equality KCI reached 95.0% native power at 8.1% Type I error.

**Limitations.** In the continuous tail study at n = 192, empirical causal-learn 0.1.4.8 KCI reached 0.0% and 3.8% calibrated power for tail agreement and switching. The GP configuration took a median warm 10.03 s in the seven-conditioner sign-switch study. The older 0.1.3.8 configuration appears in the Gaussian graph comparison.

[Bandwidth and Gaussian-process sensitivity](../../results/sensitivity/README.md#which-kci-bandwidth-mattered) · [Sign-changing association and tail dependence](../../results/extension-accuracy/accuracy/README.md) · [Continuous and ordinal endpoints](../../results/typed-mixed/accuracy/README.md#continuous-and-ordinal-endpoints) · [Earlier causal-learn version in Gaussian graph runs](../../results/graph-gaussian/README.md)

**Tuning.** In causal-learn 0.1.4.8 at n = 288 with seven conditioners, changing only the conditioning bandwidth rule from empirical to median raised calibrated sign-switch power from 10.0% to 85.0%.

**Shared nonlinear parent.** Compare [native Type I error and power in both directions](../../results/shared-parent/README.md) for four settings on the same samples. Compare those results with [nonlinear direct effects](../../results/shared-parent/direct/README.md) on the same covariates. Check the attained null rejection after calibration. The [tuning overview](../../results/sensitivity/coverage.md) covers four other designs.

**Larger graph samples.** At n = 1,024 compare [RCoT with 25 and 100 features](../../results/frequency/large-rcot/README.md) with empirical KCI, kernel ridge GCM and stopping after marginal HSIC. All used the same 48 graphs.

**Changing the bandwidth on Z alone.** See the [prediction on 48 new graphs](../../results/frequency/width-prediction/README.md). The [lower HSIC thresholds](../../results/frequency/baseline/lower/README.md) show why the marginal comparison depends on the threshold grid.

**When does weighted GCM help?** Compare [WGCM, unweighted GCM and median KCI](../../results/shared-parent/weighted/README.md) on the same samples. WGCM uses additive regression and GCM uses kernel ridge regression here. Both the regression and the statistic change.

**What does conditioning add?** Compare with stopping at HSIC on [sine and cosine](../../results/frequency/baseline/README.md) and [tanh graphs](../../results/frequency/monotone/screen/README.md). The [pilot comparison](../../results/frequency/pilot/README.md) selects a setting on separate labeled graphs.

**Settings in graph search.** Compare [direct edge recall and fixed nulls](../../results/frequency/selector/README.md), [orientation errors](../../results/frequency/settings/orientation/README.md) and [new monotone graphs](../../results/frequency/monotone/README.md). The RCIT and RCoT comparisons use 25 and 100 conditioning features.

**PC-Stable on nonmonotone additive equations.** The [paired searches](../../results/frequency/README.md) compare empirical KCI and kernel ridge GCM with the same marginal test. Compare [n = 256 and 1,024](../../results/frequency/size/README.md) at the same search threshold and parent function. At n = 256 and frequency .4, [changing KCI configuration](../../results/frequency/balanced/README.md) changed the sign of the difference at α = .10. Check [fixed nulls by conditioning order](../../results/frequency/nulls/README.md) and [penalty selection in PC-Stable](../../results/frequency/cv/README.md). The [collider comparison](../../results/collider-baselines/README.md) addresses a separate decision.

**Conditioning dimension.** Compare [40 width, ridge and null configurations](../../results/kci-dimension/README.md) and the GP pilot. At 100 covariates the benchmark's dense balanced kernel with doubled Z width, ridge 1 and a Gamma reference rejected 4.55% of nulls under near cancellation and 57.40% under reinforcement. Empirical causal-learn KCI rejected 0.65% and 7.15% on those same draws. [Paired comparison and repeated tuning](../../results/kci-controls/README.md). These follow-up results are separate from the ratings.

**Conservative settings.** With 100 covariates, causal-learn KCI with median widths on the joint input and Y and an empirical width on Z rejected 0.40% and 2.90% of nulls under cancellation and reinforcement. Power against a positive innovation correlation of 3/16 was 25.10% and 61.55%. At 20 covariates its earlier linear and curved null rates were 20.83% and 21.67%. [All 22 settings and their power](../../results/kci-conservative/README.md) · [Dimension comparison](../../results/kci-dimension/rates.csv)

## Results by configuration and input type

The tables cover the earlier standalone simulations and external network queries. The historical size symbol summarizes eligible null settings at 5%. The median power, difference in percentage points from the matched family median, repeat percentages and omissions use the original ratings. [Individual rates and completion counts](evidence.csv)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`kci_rbf_median`](#kci-rbf-median) · [`kci_causal_learn`](#kci-causal-learn) · [`kci_causal_learn_0138`](#kci-causal-learn-0138) · [`kci_causal_learn_median`](#kci-causal-learn-median) · [`kci_causal_learn_gp`](#kci-causal-learn-gp) · [`kci_rbf_delta`](#kci-rbf-delta)

<a name="kci-rbf-median"></a>

### KCI with median-bandwidth RBF and gamma null

`kci_rbf_median` · NumPy/SciPy · Minimum conditioning variables 0.

standardized (X,Z), Y, Z, separate nonzero median distance widths, unnormalized Gram ridge 0.001, full dense gamma moments, HSIC for empty Z.

**Original shared panel with 240 nulls per setting.** Native Type I error was [2.9–100.0% across 12 continuous settings](README.md#continuous-inputs). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 7.5% [1] | ○ [1] †<br>59.00% repeat | With screen · Unrated [0]<br>No screen · Unrated [1] | — | — |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)

<a name="kci-causal-learn"></a>

### KCI with causal-learn 0.1.4.8

`kci_causal_learn` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian empirical bandwidths, gamma null, no GP, HSIC for empty Z.

**Native Type I error in separate follow-ups.** [Four designs 7.50–15.00%](../../results/budget-scale/README.md) [4] · [Shared parent 9.30–14.50%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Post hoc comparison on 240 nulls per setting.** Native Type I error was [1.25–24.58% across 8 continuous settings](README.md#continuous-inputs). This empirical bandwidth configuration joined the comparison after the original evaluation. At n = 256 with 50 conditioning variables in the linear design, calibrated power against the stronger local alternative was 69.6% for empirical KCI and 32.1% for dense median KCI. Attained Type I error after calibration was 6.25% and 4.58%, respectively. [Rates and intervals](../../results/kci-dimension/rates.csv)

**Paired linear nulls.** The observed range of native Type I error was 0.65–20.05% across both signs and five conditioning dimensions. This separate study used 2,000 pairs of datasets at n = 256 per dimension. [Compare configurations](README.md#linear-nulls-under-both-signs) · [Counts and intervals](../../results/sign-dimensions/rates.csv)

| Design | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| Near cancellation | 8.80% | 12.40% | 19.40% | 7.65% | 0.65% |
| Reinforcement | 8.60% | 12.95% | 20.05% | 10.80% | 7.15% |

For power against opposite directions of dependence, see the [separate comparison of positive and negative alternatives](../../results/direction/README.md).

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 3.1–31.5% [8] | × [8]<br>100.00% repeat | **Unstable grade** · With screen · Variable [12] †<br>68.60% repeat<br>1/2 changed<br>No screen · Variable [16] · Stability untested | 9.8% | +0.8 |

**Power by design.** Omitting `gaussian_copula` changes the continuous grade from Variable to Standard.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv)

<a name="kci-causal-learn-0138"></a>

### KCI with causal-learn 0.1.3.8

`kci_causal_learn_0138` · causal-learn==0.1.3.8 · Minimum conditioning variables 0.

Gaussian empirical bandwidths, gamma null, no GP, HSIC for empty Z.

The rating sources have no comparable rows for this configuration.

The [Gaussian PC-Stable results](../../results/graph-gaussian/README.md) include the older causal-learn implementation.

<a name="kci-causal-learn-median"></a>

### KCI with causal-learn median width

`kci_causal_learn_median` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian median bandwidths, gamma null, no GP, HSIC for empty Z.

**Native Type I error in separate follow-ups.** [Linear d ≥ 20 28.30–85.15%](../../results/paired-grid/README.md) [6] · [Four designs 6.88–10.63%](../../results/budget-scale/README.md) [4] · [Shared parent 6.20–7.10%](../../results/shared-parent/README.md) [4]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | Standalone 4.2–12.5% [4] | × [4]<br>99.40% repeat | **Unstable grade** · With screen · Standard [8] †<br>59.70% repeat<br>1/2 changed<br>No screen · Standard [8] · Stability untested | 39.0% | +6.7 |

**Power by design.** Omitting `tail_coupling` changes the continuous grade from Standard to Strong.

<a name="kci-causal-learn-gp"></a>

### KCI with causal-learn GP-tuned Z nuisance fits

`kci_causal_learn_gp` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian empirical endpoint bandwidths, GP-tuned conditioning kernels and ridge penalties, gamma null, default KCI unconditional fallback.

**Native Type I error in separate follow-ups.** [Shared parent 5.20%](../../results/shared-parent/gp/README.md) [1]. Brackets count settings. [Designs and sample sizes](README.md#compare-configurations)

**Two linear Gaussian nulls.** [At d = 3](../../results/gp-sign/README.md), GP KCI rejected 5.20% and 4.75% in the two linear null designs, versus 12.40% and 12.95% for empirical KCI. Allow for about 3.4 seconds per call in this run. Across 4,000 calls, 2,072 raised convergence warnings. [GP KCI and GCM on a shared nonlinear cause](../../results/shared-parent/gp/README.md) show how power depends on the regression setting and effect direction.

**GP fitting in seven continuous settings.** With 2, 3 or 7 covariates, GP KCI rejected 3.25–6.75% of 400 null draws per setting. Some sample sizes reused observations. On the sign-switching copula at n = 288 and d = 7, GP and empirical KCI had native Type I error of 3.25% and 27.25%, with power of 93.0% and 49.5%. Independent calibration gave both 4.25% Type I error. Power was 93.5% versus 10.0%, a paired difference of 83.5 points [76.5, 90.0]. Median warm calls took 10.03 s and 47 ms. All 1,200 GP calls returned p-values, with convergence warnings on 318. [Rates](../../results/sensitivity/rates.csv) · [Costs](../../results/sensitivity/resources.csv)

Calibrated GP power was 5.0% and 4.0% on two tail alternatives at d = 3. In a [separate linear pilot](../../results/kci-dimension/gp.csv) GP rejected 36 of 58 completed nulls at d = 20 (two timeouts) and 60 of 60 at d = 50.

The [bandwidth sensitivity experiment](../../results/sensitivity/README.md#which-kci-bandwidth-mattered) reports the GP path separately from the rating sources.

<a name="kci-rbf-delta"></a>

### Dense KCI with RBF × equality kernels

`kci_rbf_delta` · NumPy/SciPy · Minimum conditioning variables 0.

Same ridge, statistic and gamma reference as median RBF KCI. nominal and ordinal columns use equality.

**Original shared panel with 240 nulls per setting.** Native Type I error was [7.9–10.4% across 3 mixed settings](README.md#mixed-covariates). [Designs and findings](../../results/challenge-v2/README.md) · [Per-case estimates and intervals](../../results/challenge-v2/rates.csv)

| Inputs | Native Type I by source | Historical size | Historical power grades | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| All | Standalone 5.6–11.2% [7] | × [7]<br>86.75% repeat | **Unstable grade** · With screen · Weak [2] †<br>14.55% repeat<br>2/2 unrated<br>**No screen · Standard [7]** · Stability untested | 55.6% | -11.9 |
| Continuous | Standalone 7.5% [1] | ○ [1] †<br>59.00% repeat | With screen · Unrated [0]<br>No screen · Unrated [1] | — | — |
| Categorical | Standalone 8.1% [1] | △ [1] †<br>33.40% repeat | With screen · Unrated [0]<br>No screen · Unrated [1] | — | — |
| Mixed | Standalone 5.6–11.2% [5] | × [5]<br>81.55% repeat | **Unstable grade** · With screen · Weak [2] †<br>15.75% repeat<br>2/2 unrated<br>**No screen · Standard [5]** · Stability untested | 55.6% | -11.9 |

**Power by design.** Omitting `mixed_cont_nominal` or `mixed_nominal_nominal` leaves too few comparisons to assign the overall and mixed grades.

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
