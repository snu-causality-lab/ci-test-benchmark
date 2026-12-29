# CI test comparison guide

[Continuous](#continuous-inputs) · [Categorical](#categorical-inputs) · [Mixed](#mixed-covariates) · [All configurations](#compare-configurations) · [How to read the ratings](#how-to-read-the-ratings)

Choose a row close to your data and compare rejection rates under conditional independence. Open a method name for assumptions, tuning, power and costs. Check whether the methods saw the same conditions before comparing their ranges.

[Choose by the types of X, Y, and Z](../methods.md#choose-a-ci-test) · [Calibrated power on common conditions](../../results/common-panel-power/README.md) · [Runtime and memory](../../results/README.md#time-and-memory) · [Discovery results](../../results/README.md#causal-discovery)

## Native Type I error on shared data

The target is **5%**. Within each row, every method received the same 240 null datasets and completed every call. Rates use each test’s own p-values before reference calibration. **n** counts observations and **d** counts conditioning variables. Differences of a few percentage points can reflect sampling variation.

[Designs and assumptions](../evaluation-plan-v2.md#new-standalone-comparisons) · [Pointwise 95% intervals](../../results/challenge-v2/rates.csv) · [Paired differences from the first test in each table](../../results/challenge-v2/paired.csv) · [Power and coverage](../../results/challenge-v2/README.md)

### Continuous inputs

Only two variables affect the endpoints. Additional columns are irrelevant. The two effects nearly cancel in the linear design. See the [sign reversal study](../../results/kci-controls/README.md) for a stronger marginal association.

| Design | n | d | [Fisher Z](fisher-z.md#fisher-z) | [OLS GCM](gcm.md#gcm-linear) | [Kernel ridge GCM](gcm.md#gcm-krr) | [RCoT](rcot.md#rcot-causal-learn) | [Dense median KCI](kci.md#kci-rbf-median) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Linear | 256 | 2 | 7.5% | 7.1% | 8.8% | 9.2% | 6.7% |
| Linear | 256 | 20 | 7.9% | 9.6% | 8.3% | 20.8% | 50.0% |
| Linear | 256 | 50 | 6.7% | 10.8% | 10.4% | 19.6% | 96.2% |
| Linear | 256 | 100 | 8.3% | 19.2% | 13.8% | 18.8% | 100.0% |
| Curved | 256 | 2 | 44.2% | 39.6% | 5.4% | 7.1% | 2.9% |
| Curved | 256 | 20 | 40.0% | 42.5% | 20.0% | 27.5% | 51.7% |
| Curved | 256 | 50 | 34.2% | 37.9% | 33.3% | 32.1% | 96.2% |
| Curved | 256 | 100 | 27.1% | 39.2% | 36.7% | 36.2% | 100.0% |
| Curved | 128 | 2 | 21.2% | 18.3% | 6.7% | 9.6% | 8.8% |
| Curved | 512 | 2 | 71.7% | 69.2% | 6.7% | 7.1% | 7.9% |
| Curved, small noise | 256 | 2 | 100.0% | 100.0% | 30.8% | 12.5% | 5.8% |
| Curved, Student t(3) | 256 | 2 | 14.2% | 12.1% | 6.7% | 5.0% | 5.4% |

### Categorical inputs

Both endpoints and all conditioning variables are binary. The number of possible conditioning strata rises from four to 64.

| Design | n | d | [Asymptotic G²](g2.md#g2-stratified-asymptotic) | [Permutation G²](g2.md#g2-stratified-perm) | [DG LRT](dg-lrt.md#dg-lrt-tetrad) | [GFCM](gfcm.md#gfcm-author) |
| --- | --- | --- | --- | --- | --- | --- |
| Binary | 256 | 2 | 5.0% | 2.9% | 3.8% | 2.5% |
| Binary | 256 | 6 | 77.5% | 5.8% | 4.2% | 3.8% |

### Mixed covariates

The endpoints are simulated. The conditioning variables are two measurements and two nominal attributes from the [Palmer penguins data](../../extension/challenge-data/README.md).

| X / Y | n | d | [GFCM](gfcm.md#gfcm-author) | [FFCI](ffci.md#ffci-tetrad) | [DG LRT](dg-lrt.md#dg-lrt-tetrad) | [RBF × equality KCI](kci.md#kci-rbf-delta) |
| --- | --- | --- | --- | --- | --- | --- |
| Continuous / continuous | 256 | 4 | 8.3% | 5.4% | 6.7% | 7.9% |
| Continuous / binary | 256 | 4 | 10.0% | 5.0% | 6.7% | 10.4% |
| Binary / binary | 256 | 4 | 7.9% | 3.8% | 6.7% | 8.3% |

## Compare configurations

**Read across a row to see where a configuration was tested.** The shared ranges link to the comparisons above. Earlier standalone simulations, [external network queries](../../results/networks/README.md) and [designed graph queries](../../results/discovery/recovery.csv) cover different conditions by method. Each range gives the lowest and highest native Type I error, with the number of settings in brackets. A dash means no eligible result here.

**Example.** The earlier OLS GCM results cover three linear Gaussian networks with [at most two conditioning variables](../../suites/networks.json). Kernel ridge GCM used separate standalone simulations. OLS GCM rejected more often than kernel ridge GCM under the null in [11 of the 12 shared continuous settings](#continuous-inputs).

**Removing the size screen changes 13 of 29 overall power grades**, including all 4 Weak grades. [CMIknnMixed](cmiknnmixed.md) gains enough comparisons for a first grade. The shared panels above and the [larger graph study](../../results/large-graphs/README.md) remain separate from both calculations.

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. Bold marks a change between two grades. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

Of the 29 overall power grades, seven met both the repeat and design count thresholds. **Five of those seven changed from Variable to Standard when one design was omitted.** [See which designs mattered](../../results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

| Configuration and earlier inputs | Shared Type I | Earlier Type I | Designed graph Type I | Calibrated power | Settings and sensitivity | Working model or statistic |
| --- | --- | --- | --- | --- | --- | --- |
| [Fisher Z partial correlation](fisher-z.md#fisher-z)<br>Continuous | [Continuous 6.7–100.0%](#continuous-inputs) [12] | Standalone 2.5–7.2% [7]<br>Network 4.0–6.9% [15] | 2.0–30.4% [30] | With screen · Variable [26]<br>91.85% repeat<br>1/6 changed<br>No screen · Variable [28] | No tuning | Partial correlation under joint Gaussianity |
| [GCM with OLS](gcm.md#gcm-linear)<br>Continuous | [Continuous 7.1–100.0%](#continuous-inputs) [12] | Network 3.8–7.3% [15] | 1.7–28.7% [30] | With screen · Standard [15]<br>100.00% repeat<br>3/3 same<br>No screen · Standard [15] | No tuning | Studentized residual covariance with conditional mean fits |
| [GCM with Gaussian kernel ridge](gcm.md#gcm-krr)<br>Continuous | [Continuous 5.4–36.7%](#continuous-inputs) [12] | Standalone 3.8–11.8% [8] | — | With screen · Variable [10]<br>97.30% repeat<br>1/2 changed<br>No screen · Variable [16] | Median width, ridge 0.001<br>Sensitive | Studentized residual covariance with conditional mean fits |
| [GCM with Gaussian kernel ridge, lower penalty](gcm.md#gcm-krr-low-ridge)<br>Continuous | — | Standalone 5.2–10.5% [4] | — | With screen · Variable [8]<br>93.25% repeat<br>1/2 changed<br>No screen · Variable [8] | Median width, ridge 0.0001<br>Sensitive | Studentized residual covariance with conditional mean fits |
| [WGCM fixed weights with GAM nuisance fits](wgcm.md#wgcm-gam-author)<br>Continuous | — | Standalone 3.8–7.8% [5] | — | With screen · Standard [10] †<br>72.30% repeat<br>1/2 changed<br>No screen · Standard [10] | Fixed sign weights and 499 null simulations<br>Unmeasured | Weighted cross-moments after GAM conditional mean fits |
| [GFCM (author)](gfcm.md#gfcm-author)<br>Continuous, Categorical, Mixed | [Categorical 2.5–3.8%](#categorical-inputs) [2]<br>[Mixed 7.9–10.0%](#mixed-covariates) [3] | Standalone 6.2–14.4% [12]<br>Network 4.7–28.3% [45] | 2.8–8.5% [50] | With screen · Variable [51]<br>82.00% repeat<br>1/14 changed<br>No screen · Variable [60] | Published spline, feature, and block-calibration defaults<br>Unmeasured | Typed residual features and cross-fitted conditional models |
| [Stratified G² with chi-square reference](g2.md#g2-stratified-asymptotic)<br>Categorical | [Categorical 5.0–77.5%](#categorical-inputs) [2] | Standalone 4.4–100.0% [5]<br>Network 3.0–10.2% [15] | 2.6–12.8% [10] | With screen · Standard [17]<br>100.00% repeat<br>4/4 same<br>**No screen · Variable [18]** | Chi-square reference<br>No tuning | Categorical contingency tables within exact Z strata |
| [Stratified G² permutation](g2.md#g2-stratified-perm)<br>Categorical | [Categorical 2.9–5.8%](#categorical-inputs) [2] | Standalone 2.5–6.2% [5] | — | With screen · Standard [2] †<br>7.80% repeat<br>1/1 unrated<br>No screen · Standard [3] | 199 within-stratum permutations<br>Limited comparison | Categorical contingency tables within exact Z strata |
| [Weighted U-statistic CI (wUCI)](wuci.md#wuci-author)<br>Categorical | — | Standalone 3.1–6.2% [2] | — | With screen · Unrated [0]<br>No screen · Unrated [0] | Author weights and 199 Monte Carlo tables<br>Unmeasured | Fixed-margin resampling of weighted categorical U-statistics |
| [Conditional Gaussian LRT (micd)](cg-lrt.md#cg-lrt-micd)<br>Mixed | — | Standalone 13.8% [1] | — | With screen · Standard [2] †<br>17.55% repeat<br>1/1 unrated<br>No screen · Standard [2] | Native small-stratum covariance fallback<br>No tuning | Conditional Gaussian likelihood ratio with chi-square reference |
| [MXM symmetric mixed regressions](mxm.md#mxm-mm)<br>Continuous, Categorical, Mixed | — | Standalone 2.5–8.1% [7]<br>Network 3.0–21.6% [30] | 2.8–7.6% [20] | With screen · Standard [31] †<br>76.65% repeat<br>9/9 same<br>**No screen · Variable [36]** | Native regression by response type, backend fit limits<br>Limited comparison | Response-type-specific regressions and a two-direction likelihood-ratio merge |
| [Degenerate Gaussian LRT (Tetrad)](dg-lrt.md#dg-lrt-tetrad)<br>Continuous, Categorical, Mixed | [Categorical 3.8–4.2%](#categorical-inputs) [2]<br>[Mixed 6.7%](#mixed-covariates) [3] | Standalone 3.1–8.8% [7]<br>Network 1.4–22.9% [30] | 1.4–7.8% [20] | With screen · Variable [34]<br>85.60% repeat<br>1/10 changed<br>No screen · Variable [37] | Tetrad's native indicator expansion and reference<br>No tuning | Gaussian likelihood ratios on numeric and indicator columns |
| [Basis function LRT, order 2 (Tetrad)](bf-lrt.md#bf-lrt-tetrad)<br>Continuous, Categorical, Mixed | — | Standalone 1.2–37.5% [7]<br>Network 1.4–33.3% [15] | 1.6–7.6% [10] | With screen · Variable [19] †<br>36.90% repeat<br>2/7 changed<br>No screen · Variable [22] | Basis truncation 2 and ridge 1e-6<br>Unmeasured | Gaussian likelihood-ratio reference after basis expansion |
| [KCI with median-bandwidth RBF and gamma null](kci.md#kci-rbf-median)<br>Continuous | [Continuous 2.9–100.0%](#continuous-inputs) [12] | Standalone 7.5% [1] | — | With screen · Unrated [0]<br>No screen · Unrated [1] | Median widths, Gram ridge 0.001<br>[Sensitive in 40-setting study](../../results/kci-dimension/README.md) | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn 0.1.4.8](kci.md#kci-causal-learn)<br>Continuous | — | Standalone 3.1–31.5% [8] | — | With screen · Variable [12] †<br>68.60% repeat<br>1/2 changed<br>No screen · Variable [16] | Empirical width rule<br>Sensitive | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn 0.1.3.8](kci.md#kci-causal-learn-0138)<br>— | — | — | — | With screen · Unrated [0]<br>No screen · Unrated [0] | Empirical width rule<br>Unmeasured | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn median width](kci.md#kci-causal-learn-median)<br>Continuous | — | Standalone 4.2–12.5% [4] | — | With screen · Standard [8] †<br>59.70% repeat<br>1/2 changed<br>No screen · Standard [8] | Median width rule<br>Sensitive | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn GP-tuned Z nuisance fits](kci.md#kci-causal-learn-gp)<br>— | — | — | — | With screen · Unrated [0]<br>No screen · Unrated [0] | GP-fitted conditioning width and ridge<br>Sensitive | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [Dense KCI with RBF × equality kernels](kci.md#kci-rbf-delta)<br>Continuous, Categorical, Mixed | [Mixed 7.9–10.4%](#mixed-covariates) [3] | Standalone 5.6–11.2% [7] | — | With screen · Weak [2] †<br>14.55% repeat<br>2/2 unrated<br>**No screen · Standard [7]** | Median RBF widths, equality on categories, ridge 0.001<br>Unmeasured | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [SplitKCI fixed holdout](splitkci.md#splitkci-fixed)<br>Continuous | — | Standalone 10.8–100.0% [4] | — | With screen · Weak [4] †<br>41.90% repeat<br>1/2 changed<br>**No screen · Standard [8]** | Held-out half, fitted nuisance settings, 199 wild draws<br>Limited comparison | Sample-split kernel conditional mean embeddings and a wild-bootstrap reference. |
| [SplitKCI fixed holdout with 1999 wild draws](splitkci.md#splitkci-fixed-1999)<br>— | — | — | — | With screen · Unrated [0]<br>No screen · Unrated [0] | Held-out half, fitted nuisance settings, 1,999 wild draws<br>Limited comparison | Sample-split kernel conditional mean embeddings and a wild-bootstrap reference. |
| [FastKCI (author)](fastkci.md#fastkci-author)<br>Continuous | — | Standalone 19.4–32.5% [2] | — | With screen · Weak [2] †<br>41.70% repeat<br>1/1 unrated<br>**No screen · Standard [4]** | Mixture size, partition draws, empirical kernel widths, ridge, spectral draw count<br>Unmeasured | Partitioned kernel computations with a spectral reference in the measured causal-learn port. |
| [SDCIT author implementation (2026 correction revision)](sdcit.md#sdcit-author)<br>Continuous | — | Standalone 3.2–61.0% [5] | — | With screen · Standard [8] †<br>53.00% repeat<br>1/2 changed<br>**No screen · Variable [10]** | Median RBF widths, 1,000 half-sample null draws, optional Blossom V backend<br>Unmeasured | Kernel self-discrepancy, with conditioning-based matching and permutation-error adjustment. |
| [RCIT (causal-learn Python port)](rcit.md#rcit-causal-learn)<br>Continuous | — | Standalone 6.5–21.8% [4] | — | With screen · Standard [8] †<br>65.10% repeat<br>2/2 same<br>No screen · Standard [8] | Median Gaussian widths, 100 Z features in the registered port, ridge and LPB4/HBE<br>Sensitive | Random Fourier features for a kernel CI statistic with residualization. |
| [RCoT (causal-learn Python port)](rcot.md#rcot-causal-learn)<br>Continuous | [Continuous 5.0–36.2%](#continuous-inputs) [12] | Standalone 5.0–27.0% [7]<br>Network 4.2–8.7% [15] | 3.6–9.5% [30] | With screen · Variable [29] †<br>64.45% repeat<br>1/5 changed<br>No screen · Variable [29] | Median width rule, 100 Z features<br>Sensitive | Conditional correlation of finite Fourier feature maps. |
| [RCoT with 25 conditioning features (causal-learn Python port)](rcot.md#rcot-causal-learn-rff25)<br>Continuous | — | Standalone 7.5–95.2% [4] | — | With screen · Standard [6] †<br>43.65% repeat<br>1/2 changed<br>**No screen · Variable [8]** | Median width rule, 25 Z features<br>Sensitive | Conditional correlation of finite Fourier feature maps. |
| [FFCI (Tetrad)](ffci.md#ffci-tetrad)<br>Continuous, Categorical, Mixed | [Mixed 3.8–5.4%](#mixed-covariates) [3] | Standalone 0.6–100.0% [12]<br>Network 2.6–67.2% [29] | 2.4–40.3% [20] | With screen · Standard [30] †<br>31.10% repeat<br>10/10 same<br>**No screen · Variable [40]** | Tetrad defaults with 10 XY and 100 Z features, ridge multiplier 1, categorical indicators<br>Limited comparison | Fourier feature residual cross-covariance with a Gamma reference. Tetrad uses a continuous delegate for all-continuous queries. |
| [MRCIT (author)](mrcit.md#mrcit-author)<br>Continuous, Categorical, Mixed | — | Standalone 3.8–100.0% [7] | — | With screen · Standard [5] †<br>60.50% repeat<br>4/4 same<br>**No screen · Variable [7]** | Author settings with 100 Z features and 10 XY features, no downsampling<br>Unmeasured | Fourier-feature residualization with native biweight preprocessing, one-hot encoding, and LPB4/HBE. |
| [MixCIT analytic (Section 4.2 reference)](mixcit.md#mixcit-analytic)<br>Mixed | — | Standalone 0.0–16.9% [2] | — | With screen · Unrated [1]<br>No screen · Unrated [1] | Automatic neighborhood size and polynomial degree, RBF or equality outcome kernel<br>Unmeasured | Local polynomial fits with exact nominal matching and an analytic overlap-variance reference. |
| [BLITZ (author)](blitz.md#blitz-author)<br>Continuous | — | Standalone 5.0–6.9% [2] | — | With screen · Standard [4] †<br>61.50% repeat<br>1/2 changed<br>No screen · Standard [4] | Author defaults with internal out-of-bag node-size selection<br>Unmeasured | Polynomial residualization and shallow tree features with an LPB4/HBE reference. |
| [CMIknn with local permutation](cmiknn.md#cmiknn-tigramite)<br>Continuous | — | Standalone 8.5–10.5% [3] | — | With screen · Standard [6] †<br>45.90% repeat<br>1/2 changed<br>No screen · Standard [6] | Estimation fraction 0.2, five shuffle neighbors, 199 permutations<br>Unmeasured | Rank-based nearest-neighbor conditional mutual information with local permutations |
| [CMIknnMixed with local permutation](cmiknnmixed.md#cmiknn-mixed)<br>Mixed | — | Standalone 1.9–8.8% [4] | — | With screen · Unrated [1]<br>No screen · Standard [4] | MSinf, estimation fraction 0.2, five shuffle neighbors, 199 permutations<br>Unmeasured | Nearest-neighbor conditional mutual information with mixed-type distances and local permutations |
| [Conditional distance covariance](conditional-distance-covariance.md#cdcsis-author)<br>Continuous | — | Standalone 5.6–18.1% [2] | — | With screen · Weak [2] †<br>33.10% repeat<br>1/1 unrated<br>**No screen · Variable [4]** | Package Gaussian bandwidth rule and 99 bootstrap draws<br>Unmeasured | Distance-covariance V-statistic with kernel smoothing in continuous Z and a local bootstrap |
| [CRT with fitted linear Gaussian X\|Z](crt.md#crt-gaussian)<br>Continuous, Mixed | — | Standalone 4.2–11.0% [6] | — | With screen · Standard [8] †<br>45.00% repeat<br>3/3 same<br>**No screen · Variable [10]** | Half-split Gaussian fit, 199 draws<br>Limited comparison | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with locally estimated continuous conditional density](crt.md#crt-local-kde)<br>Continuous, Mixed | — | Standalone 4.5–12.0% [7] | — | With screen · Standard [4] †<br>57.05% repeat<br>2/2 same<br>**No screen · Variable [12]** | Half-split local KDE, 199 draws<br>Limited comparison | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with locally estimated binary conditional law](crt.md#crt-local-binary)<br>— | — | — | — | With screen · Unrated [0]<br>No screen · Unrated [0] | Half-split local Bernoulli fit, 199 draws<br>Limited comparison | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with known X\|Z](crt.md#crt-oracle)<br>Continuous, Mixed | — | Standalone 1.9–6.2% [10] | — | With screen · Unrated [0]<br>No screen · Unrated [0] | Known conditional law, 199 draws<br>Unmeasured | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CIml symmetric (author)](ciml.md#ciml-author)<br>Continuous, Mixed | — | Standalone 1.2–8.1% [3] | — | With screen · Standard [4] †<br>62.30% repeat<br>1/2 changed<br>**No screen · Variable [6]** | Author model and preprocessing grid, 1,000 swaps per fold, 10 folds through n = 1,000<br>Unmeasured | Cross-validated machine-learning predictions with prediction swaps and directional p-value combination |

## How to read the ratings

**Historical native size at 5%.** Method pages retain the original symbols for the earlier standalone and external network studies. ○ means every eligible null estimate was between 2.5% and 7.5%. × flags at least one setting where rejection was at least 10% even if every failed call is counted as a nonrejection, with a pointwise 95% lower interval above 5% among valid answers. △ covers other patterns, including conservative rates. An eligible row has at least 95% completion. A symbol can summarize a single setting. The designed-graph range comes from [fully completed fixed-query trials in the PC-Stable and FCI study](../../results/discovery/recovery.csv).

**Power after calibration.** We compare the same alternative at the same strength, sample size, and query workload within each run. Both rules require complete null and alternative results and at least three eligible method families. The original screen also requires an attained calibrated Type I error from 2.5% to 7.5%. We recompute the reference under each rule as the median of the eligible family medians. Strong and Weak mean the median power difference is at least +10 or at most −10 percentage points. Standard covers the middle. Variable takes precedence when both a gain and a loss reach 10 points across the comparisons. Unrated means fewer than two comparisons. Oracle tests are excluded from the rankings. Relative power can be high when absolute power is low.

**Ties and coverage.** A reference p-value tied with the test p-value counts against rejection. When many values tie at the minimum, the smallest attainable rank can exceed 5%. External networks use pooled reference queries from other draws of the same fitted network. These queries can share observations. The [comparison by calibration rule](power-by-rule.csv) shows grades and comparison counts under inclusive ranks and the original fractional boundary on networks.

Each configuration can receive its rating from a different set of alternatives. For comparisons on the same eligible conditions, see the [network panels under both rules](../../results/networks/rank-calibration/README.md) and [standalone panels](../../results/common-panel-power/README.md).

**Working assumptions and settings.** Read the working-model column for assumptions such as joint Gaussianity, a regression model, or a known conditional law. A Gaussian kernel specifies similarity between observations. The settings column shows choices the benchmark fixes or estimates automatically.

**Sensitivity.** The labels summarize method-family evidence. Sensitive or Varies by scenario indicates observed changes across settings. Limited comparison means the guide has a narrow setting or implementation contrast. Unmeasured indicates a lack of controlled tuning evidence in this guide. No tuning refers to the measured configuration.

The rating sources are the [frozen holdout](../../results/holdout-frozen/summary/README.md), [extension](../../results/extension-accuracy/accuracy/README.md), [corrected categorical replay](../../results/extension-categorical/accuracy/README.md), [GFCM/FFCI comparison](../../results/gfcm-ffci/accuracy/README.md), [typed scenarios](../../results/typed-mixed/accuracy/README.md), and [fixed queries from external networks](../../results/networks/README.md). The categorical replay replaces the corresponding extension rows. Matched-null and cross-fitted calibration use simulated reference nulls. Some settings share a generator or samples. The guide uses descriptive thresholds. The result pages provide uncertainty, design details, and additional studies.

[Standalone and original network evidence](evidence.csv) · [Network evidence using inclusive ranks](network-ranks.csv) · [Configuration catalog](../../results/typed-mixed/catalog/README.md) · [Rebuild this guide](../../extension/build_method_profiles.py)
