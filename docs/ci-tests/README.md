# CI test comparison guide

[Tuning coverage](../../results/sensitivity/coverage.md) · [Continuous](#continuous-inputs) · [Paired linear nulls](#linear-nulls-under-both-signs) · [Categorical](#categorical-inputs) · [Mixed](#mixed-covariates) · [All configurations](#compare-configurations) · [Historical power grades](#historical-power-grades)

These tables show how rejection rates depend on the data generator and the choice of implementation. Open a method name for assumptions, tuning, power and costs. A rate close to 5% in one row gives little evidence about adjustment in a different design.

[Choose by the types of X, Y, and Z](../methods.md#choose-a-ci-test) · [Calibrated power on common conditions](../../results/common-panel-power/README.md) · [Runtime and memory](../../results/README.md#time-and-memory) · [Discovery results](../../results/README.md#causal-discovery)

## Native Type I error on shared data

The CI tests target **5%**. In the original panels, the tests in each row used the same 240 null datasets and their own p-values. All reported calls completed. **n** counts observations and **d** counts conditioning variables. Differences of a few percentage points can reflect sampling variation. A [separate comparison](#linear-nulls-under-both-signs) used 2,000 pairs per dimension.

Each table also gives the highest observed rate on [fixed queries from fitted networks](../../results/networks/README.md) across three networks and five sample sizes. These rates include marginal queries where available. [Queries that require adjustment in the graph](../../results/networks/adjustment/README.md) form a smaller subset.

**Follow-ups on the same draws.** The original panels were fixed before evaluation. We added empirical KCI and the [Fisher Z control ignoring Z](../../results/challenge-v2/README.md#what-happens-if-we-ignore-z) after inspecting the results. For mixed data we used [rank permutation and exact tests](../../results/mixed-marginal/README.md). Controls test marginal association. They can reject when conditional independence holds. A dash marks an untested case.

[Original design](../evaluation-plan-v2.md#new-standalone-comparisons) · [Original pointwise 95% intervals](../../results/challenge-v2/rates.csv) · [Original paired differences](../../results/challenge-v2/paired.csv) · [Power and coverage](../../results/challenge-v2/README.md)

### Continuous inputs

Only two variables affect the endpoints. In the linear design their contributions to marginal covariance nearly cancel. Ignoring Z gives 24 rejections in 240 draws. All four dimensions reuse the same endpoints. See the [paired sign reversal](../../results/sign-extension/README.md) for stronger marginal association.

**KCI depends on its configuration.** At 100 conditioning variables in the linear design, dense median KCI rejected 240 of 240 nulls and empirical causal-learn KCI rejected 3. The latter uses causal-learn 0.1.4.8. The implementations differ in preprocessing as well as bandwidth. [Post hoc rates and intervals](../../results/kci-dimension/rates.csv) · [40 configurations](../../results/kci-dimension/README.md) · [Six dense KCI settings near 5%](../../results/kci-screen/README.md) · [Including conservative settings](../../results/kci-conservative/README.md)

| Design | n | d | [Fisher Z](fisher-z.md#fisher-z) | [OLS GCM](gcm.md#gcm-linear) | [Kernel ridge GCM](gcm.md#gcm-krr) | [RCoT](rcot.md#rcot-causal-learn) | [Dense median KCI](kci.md#kci-rbf-median) | [Empirical KCI](kci.md#kci-causal-learn)<br>Post hoc | [Ignoring Z](../../results/size-selection/challenge-marginal.csv)<br>Control |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Linear | 256 | 2 | 7.5% | 7.1% | 8.8% | 9.2% | 6.7% | 9.58% | 10.0% |
| Linear | 256 | 20 | 7.9% | 9.6% | 8.3% | 20.8% | 50.0% | 23.75% | 10.0% |
| Linear | 256 | 50 | 6.7% | 10.8% | 10.4% | 19.6% | 96.2% | 10.42% | 10.0% |
| Linear | 256 | 100 | 8.3% | 19.2% | 13.8% | 18.8% | 100.0% | 1.25% | 10.0% |
| Curved | 256 | 2 | 44.2% | 39.6% | 5.4% | 7.1% | 2.9% | 5.83% | — |
| Curved | 256 | 20 | 40.0% | 42.5% | 20.0% | 27.5% | 51.7% | 21.67% | — |
| Curved | 256 | 50 | 34.2% | 37.9% | 33.3% | 32.1% | 96.2% | 24.58% | — |
| Curved | 256 | 100 | 27.1% | 39.2% | 36.7% | 36.2% | 100.0% | 12.08% | — |
| Curved | 128 | 2 | 21.2% | 18.3% | 6.7% | 9.6% | 8.8% | — | — |
| Curved | 512 | 2 | 71.7% | 69.2% | 6.7% | 7.1% | 7.9% | — | — |
| Curved, small noise | 256 | 2 | 100.0% | 100.0% | 30.8% | 12.5% | 5.8% | — | — |
| Curved, Student t(3) | 256 | 2 | 14.2% | 12.1% | 6.7% | 5.0% | 5.4% | — | — |

**Highest observed null rejection on fitted networks, including order 0 where available.** Fisher Z 6.9% (ECOLI70, n = 100) · OLS GCM 7.3% (ECOLI70, n = 100) · RCoT 8.7% (ECOLI70, n = 500). [Counts and intervals](../../results/networks/methods.csv) · [Marginally d-connected pairs](../../results/networks/adjustment/README.md)

#### Linear nulls under both signs

**Each cell gives near cancellation / reinforcement.** In a separate study, each configuration used the same 2,000 pairs of linear Gaussian datasets per dimension at n = 256. Conditional independence holds under both signs. One coefficient changes sign within each pair. Only two covariates affect the endpoints. Adding columns leaves the endpoints fixed.

| Configuration | d = 2 | d = 3 | d = 20 | d = 50 | d = 100 |
| --- | --- | --- | --- | --- | --- |
| [GFCM](gfcm.md#gfcm-author) | 8.00% / 7.90% | 9.85% / 9.90% | 19.25% / 20.90% | 12.65% / 12.75% | 13.00% / 13.20% |
| [FFCI](ffci.md#ffci-tetrad) | 5.90% / 6.20% | 6.20% / 6.05% | 8.20% / 17.70% | 8.90% / 56.70% | 9.20% / 71.10% |
| [Fisher Z](fisher-z.md#fisher-z) | 5.05% / 5.05% | 4.90% / 4.90% | 5.15% / 5.15% | 4.95% / 4.95% | 5.40% / 5.40% |
| [OLS GCM](gcm.md#gcm-linear) | 5.25% / 5.25% | 5.15% / 5.15% | 6.00% / 6.00% | 7.70% / 7.70% | 13.10% / 13.10% |
| [Kernel ridge GCM](gcm.md#gcm-krr) | 6.00% / 6.05% | 5.85% / 5.95% | 7.30% / 7.55% | 7.05% / 8.45% | 9.20% / 14.65% |
| [RCoT](rcot.md#rcot-causal-learn) | 6.10% / 6.75% | 10.85% / 10.75% | 18.00% / 18.70% | 19.05% / 27.55% | 20.40% / 48.55% |
| [Empirical causal-learn KCI](kci.md#kci-causal-learn) | 8.80% / 8.60% | 12.40% / 12.95% | 19.40% / 20.05% | 7.65% / 10.80% | 0.65% / 7.15% |
| Causal-learn KCI, median XY | 7.30% / 7.50% | 11.45% / 10.65% | 20.65% / 21.55% | 7.25% / 9.60% | 0.40% / 2.90% |
| Benchmark KCI, balanced, Z width ×2, ridge 1 | 4.90% / 4.50% | 4.85% / 4.75% | 4.05% / 10.75% | 3.95% / 31.30% | 4.55% / 57.40% |

**Similar rates can both exceed 5%.** At d = 3, empirical causal-learn KCI rejected 248 of 2,000 nulls under near cancellation (pointwise 95% Wilson interval 11.03%–13.92%). These fixed queries do not measure errors in an adaptive graph search.

**With GP fitting**, causal-learn KCI rejected [5.20% / 4.75% at d = 3](../../results/gp-sign/README.md). This configuration was only evaluated at d = 3 in the paired study. Median elapsed time was about 3.4 seconds.

**The KCI rows use different kernels.** Median XY uses median widths for (X, Z) and Y with an empirical width for Z. The final row uses the benchmark's dense implementation, scales Z by 1/√d in the joint kernel and uses a Gamma reference. The [six settings near 5% in the earlier screen](../../results/kci-screen/README.md) all used this dense implementation with ridge 1 across three kernel choices and two null approximations.

**Settings and sample size.** Compare [fixed and cross-validated regression penalties](../../results/paired-grid/cv/README.md), [GCM and RCoT at n = 1,024](../../results/paired-grid/size/README.md) and [FFCI after permuting Z](../../results/sign-defaults/permutation/README.md). These follow-ups do not enter the ratings.

[Counts and intervals](../../results/sign-dimensions/rates.csv) · [Paired differences](../../results/sign-dimensions/README.md) · [GFCM and FFCI defaults](../../results/sign-defaults/README.md) · [Design](../sign-dimensions-plan.md)

### Categorical inputs

All variables are binary. The number of possible strata rises from four to 64. The shared causes nearly cancel before thresholding. A Fisher Z test ignoring Z rejected only 12 of 240 times on the endpoints shared by both rows. It uses a Gaussian reference even here. On [2,000 fresh pairs](../../results/binary-sign/README.md), reversing one coefficient raised the control from 6.65% to 76.20%. Permutation G², DG LRT and GFCM remained between 4.65% and 5.75%.

| Design | n | d | [Asymptotic G²](g2.md#g2-stratified-asymptotic) | [Permutation G²](g2.md#g2-stratified-perm) | [DG LRT](dg-lrt.md#dg-lrt-tetrad) | [GFCM](gfcm.md#gfcm-author) | [Ignoring Z](../../results/size-selection/challenge-marginal.csv)<br>Control |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Binary | 256 | 2 | 5.0% | 2.9% | 3.8% | 2.5% | 5.0% |
| Binary | 256 | 6 | 77.5% | 5.8% | 4.2% | 3.8% | 5.0% |

**Highest observed null rejection on fitted networks, including order 0 where available.** Asymptotic G² 10.2% (INSURANCE, n = 250) · DG LRT 5.9% (ALARM, n = 100) · GFCM 28.3% (ALARM, n = 500). [Counts and intervals](../../results/networks/methods.csv) · [Marginally d-connected pairs](../../results/networks/adjustment/README.md)

### Mixed covariates

The endpoints are simulated. The conditioning variables are two measurements and two nominal attributes from the [Palmer penguins data](../../extension/challenge-data/README.md).

| X / Y | n | d | [GFCM](gfcm.md#gfcm-author) | [FFCI](ffci.md#ffci-tetrad) | [DG LRT](dg-lrt.md#dg-lrt-tetrad) | [RBF × equality KCI](kci.md#kci-rbf-delta) | [Ignoring Z](../../results/mixed-marginal/README.md)<br>Control |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Continuous / continuous | 256 | 4 | 8.3% | 5.4% | 6.7% | 7.9% | 54.2% |
| Continuous / binary | 256 | 4 | 10.0% | 5.0% | 6.7% | 10.4% | 25.4% |
| Binary / binary | 256 | 4 | 7.9% | 3.8% | 6.7% | 8.3% | 15.0% |

**Highest observed null rejection on fitted networks, including order 0 where available.** GFCM 20.7% (MEHRA, n = 1,000) · FFCI 67.2% (HEALTHCARE, n = 2,000) · DG LRT 22.9% (HEALTHCARE, n = 2,000). [Counts and intervals](../../results/networks/methods.csv) · [Marginally d-connected pairs](../../results/networks/adjustment/README.md)

**Scope of the power comparisons.** All three shared alternatives use nonnegative latent innovation correlations. Avoid choosing a test from those power estimates alone when the direction is unknown. A [paired follow-up](../../results/direction/README.md) reversed the correlation while holding the common causes fixed. With two covariates in the curved model, empirical KCI trailed Fisher Z by 22.9 percentage points after calibration in the positive direction and led by 40.4 points in the negative direction. Their native null rejection rates were 5.8% and 44.2%. Among the four tests with observed native size at or below 7.5% there, [kernel ridge GCM](../../results/direction/pairs/README.md) had the highest observed power in both directions. A different question is whether the association changes sign *within* a dataset. See the [separate sign-changing and tail alternatives](../../results/extension-accuracy/accuracy/README.md).

**Using CI tests in PC-Stable.** On HEALTHCARE, choosing a test by fixed-query balanced accuracy cost 8.54 and 10.73 adjacency F1 points relative to GFCM in the two splits when training on other networks. Training on the target still cost 9.10 and 11.90 points. Across the other eight targets, the intervals with reselection included zero under either rule. Changing [which 16 queries entered selection](../../results/networks/healthcare-bank/subsets/README.md) often recovered much of the loss on this target. [Both training sources and all target omissions](../../results/networks/local/README.md) · [Collider decisions](../../results/collider-rules/README.md)

## Compare configurations

Each range shows native null rejection at 5% **within one study and one configuration**. Brackets count settings. A dash means no eligible result in the studies shown. Designs and sample sizes differ across studies. Compare tests on shared settings before interpreting a range.

- **Shared simulations.** Continuous, categorical and mixed panels used 240 datasets per setting. Paired linear nulls used 2,000 per sign and dimension. The [additional linear settings](../../results/paired-grid/README.md) cover d = 20, 50 and 100 only. The [binary signs](../../results/binary-sign/README.md) use 2,000 per sign at d = 6.
- **Four designs** shows the same setting on [four evaluation mechanisms](../../results/sensitivity/coverage.md) with n = 160 and 160 datasets each. **Shared parent** uses [1,000 nulls per setting](../../results/shared-parent/README.md) at n = 256, two frequencies and d = 2 or 3. GP KCI covers only ω = 1.6 and d = 3 there.
- **Graph queries.** Network includes all available orders, including order 0 (empty Z). The range for orders 1–2 excludes marginal queries. **Connected** restricts those orders to pairs that are d-connected before conditioning and d-separated given Z. Designed graphs use a separate query bank.

For Connected, [10/15 cells] means that 10 of the 15 network and sample size combinations had at least one such question and at least 95% completion. **0.0% means zero observed rejections.** A cell with no such questions contributes no rate. The continuous panel has just two distinct connected questions across five sample sizes. Marginal association can be weak even for d-connected pairs. Check the [control ignoring Z and the paired differences](../../results/networks/adjustment/README.md) before interpreting low rejection as successful adjustment.

Other simulations and fitted networks also require at least 95% completion per setting, checked separately for each query subset. The original ratings exclude the shared studies and GP sensitivity results.

[Other simulations and network queries](evidence.csv) · [By conditioning order](../../results/networks/strata.csv) · [Designed graph queries](../../results/discovery/recovery.csv) · [Power on common conditions](../../results/common-panel-power/README.md)

| Configuration and earlier inputs | Shared simulations | Other simulations | Graph queries | Settings and sensitivity | Working model or statistic |
| --- | --- | --- | --- | --- | --- |
| [Fisher Z partial correlation](fisher-z.md#fisher-z)<br>Continuous | [Continuous 6.7–100.0%](#continuous-inputs) [12]<br>[Paired 4.90–5.40%](#linear-nulls-under-both-signs) [10]<br>[Shared parent 18.20–93.40%](../../results/shared-parent/README.md) [4] | Standalone 2.5–7.2% [7] | Network 4.0–6.9% [15] (all orders)<br>Orders 1–2 3.6–7.3% [15]<br>Connected 0.0–8.3% [10/15 cells]<br>Designed 2.0–30.4% [30] | No tuning | Partial correlation under joint Gaussianity |
| [GCM with OLS](gcm.md#gcm-linear)<br>Continuous | [Continuous 7.1–100.0%](#continuous-inputs) [12]<br>[Paired 5.15–13.10%](#linear-nulls-under-both-signs) [10] | — | Network 3.8–7.3% [15] (all orders)<br>Orders 1–2 3.1–7.3% [15]<br>Connected 0.0–10.4% [10/15 cells]<br>Designed 1.7–28.7% [30] | No tuning | Studentized residual covariance with conditional mean fits |
| [GCM with Gaussian kernel ridge](gcm.md#gcm-krr)<br>Continuous | [Continuous 5.4–36.7%](#continuous-inputs) [12]<br>[Paired 5.85–14.65%](#linear-nulls-under-both-signs) [10]<br>[Four designs 6.88–10.00%](../../results/budget-scale/README.md) [4]<br>[Shared parent 6.00–9.00%](../../results/shared-parent/README.md) [4] | Standalone 3.8–11.8% [8] | — | Median width, ridge 0.001<br>Sensitive | Studentized residual covariance with conditional mean fits |
| [GCM with Gaussian kernel ridge, lower penalty](gcm.md#gcm-krr-low-ridge)<br>Continuous | [Linear d ≥ 20 10.35–14.50%](../../results/paired-grid/README.md) [6]<br>[Four designs 6.25–11.25%](../../results/budget-scale/README.md) [4]<br>[Shared parent 6.00–6.60%](../../results/shared-parent/README.md) [4] | Standalone 5.2–10.5% [4] | — | Median width, ridge 0.0001<br>Sensitive | Studentized residual covariance with conditional mean fits |
| [WGCM fixed weights with GAM nuisance fits](wgcm.md#wgcm-gam-author)<br>Continuous | — | Standalone 3.8–7.8% [5] | — | Fixed sign weights and 499 null simulations<br>Unmeasured | Weighted cross-moments after GAM conditional mean fits |
| [GFCM (author)](gfcm.md#gfcm-author)<br>Continuous, Categorical, Mixed | [Categorical 2.5–3.8%](#categorical-inputs) [2]<br>[Mixed 7.9–10.0%](#mixed-covariates) [3]<br>[Paired 7.90–20.90%](#linear-nulls-under-both-signs) [10]<br>[Binary signs 5.45–5.70%](../../results/binary-sign/README.md) [2] | Standalone 6.2–14.4% [12] | Network 4.7–28.3% [45] (all orders)<br>Orders 1–2 3.9–21.1% [45]<br>Connected 0.0–19.3% [35/45 cells]<br>Designed 2.8–8.5% [50] | Published spline, feature, and block-calibration defaults<br>Unmeasured | Typed residual features and cross-fitted conditional models |
| [Stratified G² with chi-square reference](g2.md#g2-stratified-asymptotic)<br>Categorical | [Categorical 5.0–77.5%](#categorical-inputs) [2]<br>[Binary signs 78.20–78.70%](../../results/binary-sign/README.md) [2] | Standalone 4.4–100.0% [5] | Network 3.0–10.2% [15] (all orders)<br>Orders 1–2 3.9–12.2% [15]<br>Connected 2.1–9.9% [10/15 cells]<br>Designed 2.6–12.8% [10] | Chi-square reference<br>No tuning | Categorical contingency tables within exact Z strata |
| [Stratified G² permutation](g2.md#g2-stratified-perm)<br>Categorical | [Categorical 2.9–5.8%](#categorical-inputs) [2]<br>[Binary signs 4.65–5.45%](../../results/binary-sign/README.md) [2] | Standalone 2.5–6.2% [5] | — | 199 within-stratum permutations<br>Limited comparison | Categorical contingency tables within exact Z strata |
| [Weighted U-statistic CI (wUCI)](wuci.md#wuci-author)<br>Categorical | — | Standalone 3.1–6.2% [2] | — | Author weights and 199 Monte Carlo tables<br>Unmeasured | Fixed-margin resampling of weighted categorical U-statistics |
| [Conditional Gaussian LRT (micd)](cg-lrt.md#cg-lrt-micd)<br>Mixed | — | Standalone 13.8% [1] | — | Native small-stratum covariance fallback<br>No tuning | Conditional Gaussian likelihood ratio with chi-square reference |
| [MXM symmetric mixed regressions](mxm.md#mxm-mm)<br>Continuous, Categorical, Mixed | — | Standalone 2.5–8.1% [7] | Network 3.0–21.6% [30] (all orders)<br>Orders 1–2 3.9–21.6% [30]<br>Connected 0.0–21.6% [25/30 cells]<br>Designed 2.8–7.6% [20] | Native regression by response type, backend fit limits<br>Limited comparison | Response-type-specific regressions and a two-direction likelihood-ratio merge |
| [Degenerate Gaussian LRT (Tetrad)](dg-lrt.md#dg-lrt-tetrad)<br>Continuous, Categorical, Mixed | [Categorical 3.8–4.2%](#categorical-inputs) [2]<br>[Mixed 6.7%](#mixed-covariates) [3]<br>[Binary signs 5.05–5.75%](../../results/binary-sign/README.md) [2] | Standalone 3.1–8.8% [7] | Network 1.4–22.9% [30] (all orders)<br>Orders 1–2 1.6–22.9% [30]<br>Connected 0.0–22.9% [25/30 cells]<br>Designed 1.4–7.8% [20] | Tetrad's native indicator expansion and reference<br>No tuning | Gaussian likelihood ratios on numeric and indicator columns |
| [Basis function LRT, order 2 (Tetrad)](bf-lrt.md#bf-lrt-tetrad)<br>Continuous, Categorical, Mixed | — | Standalone 1.2–37.5% [7] | Network 1.4–33.3% [15] (all orders)<br>Orders 1–2 1.3–33.3% [15]<br>Connected 0.0–33.3% [15/15 cells]<br>Designed 1.6–7.6% [10] | Basis truncation 2 and ridge 1e-6<br>Unmeasured | Gaussian likelihood-ratio reference after basis expansion |
| [KCI with median-bandwidth RBF and gamma null](kci.md#kci-rbf-median)<br>Continuous | [Continuous 2.9–100.0%](#continuous-inputs) [12] | Standalone 7.5% [1] | — | Median widths, Gram ridge 0.001<br>[Sensitive in 40-setting study](../../results/kci-dimension/README.md) | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn 0.1.4.8](kci.md#kci-causal-learn)<br>Continuous | Post hoc<br>[Continuous 1.25–24.58%](#continuous-inputs) [8]<br>[Paired 0.65–20.05%](#linear-nulls-under-both-signs) [10]<br>[Four designs 7.50–15.00%](../../results/budget-scale/README.md) [4]<br>[Shared parent 9.30–14.50%](../../results/shared-parent/README.md) [4] | Standalone 3.1–31.5% [8] | — | Empirical width rule<br>Sensitive | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn 0.1.3.8](kci.md#kci-causal-learn-0138)<br>— | — | — | — | Empirical width rule<br>Unmeasured | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn median width](kci.md#kci-causal-learn-median)<br>Continuous | [Linear d ≥ 20 28.30–85.15%](../../results/paired-grid/README.md) [6]<br>[Four designs 6.88–10.63%](../../results/budget-scale/README.md) [4]<br>[Shared parent 6.20–7.10%](../../results/shared-parent/README.md) [4] | Standalone 4.2–12.5% [4] | — | Median width rule<br>Sensitive | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [KCI with causal-learn GP-tuned Z nuisance fits](kci.md#kci-causal-learn-gp)<br>Continuous (sensitivity study) | [GP, d = 3, 5.20% / 4.75%](../../results/gp-sign/README.md)<br>[Shared parent 5.20%](../../results/shared-parent/gp/README.md) [1] | [Sensitivity 3.25–6.75%](../../results/sensitivity/rates.csv) [7]<br>[Pilot d = 20, 36/58 and d = 50, 60/60](../../results/kci-dimension/gp.csv) | — | GP-fitted conditioning width and ridge<br>Sensitive | Fits two Gaussian processes for the conditioning kernels and penalties. |
| [Dense KCI with RBF × equality kernels](kci.md#kci-rbf-delta)<br>Continuous, Categorical, Mixed | [Mixed 7.9–10.4%](#mixed-covariates) [3] | Standalone 5.6–11.2% [7] | — | Median RBF widths, equality on categories, ridge 0.001<br>Unmeasured | Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns. |
| [SplitKCI fixed holdout](splitkci.md#splitkci-fixed)<br>Continuous | — | Standalone 10.8–100.0% [4] | — | Held-out half, fitted nuisance settings, 199 wild draws<br>Limited comparison | Sample-split kernel conditional mean embeddings and a wild-bootstrap reference. |
| [SplitKCI fixed holdout with 1999 wild draws](splitkci.md#splitkci-fixed-1999)<br>— | — | — | — | Held-out half, fitted nuisance settings, 1,999 wild draws<br>Limited comparison | Sample-split kernel conditional mean embeddings and a wild-bootstrap reference. |
| [FastKCI (causal-learn 0.1.4.8)](fastkci.md#fastkci-author)<br>Continuous | — | Standalone 19.4–32.5% [2] | — | Mixture size, partition draws, empirical kernel widths, ridge, spectral draw count<br>Unmeasured | Partitioned kernel computations with a spectral reference in the measured causal-learn port. |
| [SDCIT author implementation (2026 correction revision)](sdcit.md#sdcit-author)<br>Continuous | — | Standalone 3.2–61.0% [5] | — | Median RBF widths, 1,000 half-sample null draws, optional Blossom V backend<br>Unmeasured | Kernel self-discrepancy, with conditioning-based matching and permutation-error adjustment. |
| [RCIT (causal-learn Python port)](rcit.md#rcit-causal-learn)<br>Continuous | [Four designs 13.13–26.88%](../../results/budget-scale/README.md) [4]<br>[Shared parent 7.20–10.10%](../../results/shared-parent/README.md) [4] | Standalone 6.5–21.8% [4] | — | Median Gaussian widths, 100 Z features in the registered port, ridge and LPB4/HBE<br>Sensitive | Random Fourier features for a kernel CI statistic with residualization. |
| [RCoT (causal-learn Python port)](rcot.md#rcot-causal-learn)<br>Continuous | [Continuous 5.0–36.2%](#continuous-inputs) [12]<br>[Paired 6.10–48.55%](#linear-nulls-under-both-signs) [10]<br>[Four designs 13.13–35.63%](../../results/budget-scale/README.md) [4]<br>[Shared parent 7.30–9.70%](../../results/shared-parent/README.md) [4] | Standalone 5.0–27.0% [7] | Network 4.2–8.7% [15] (all orders)<br>Orders 1–2 3.4–9.9% [15]<br>Connected 0.0–8.3% [10/15 cells]<br>Designed 3.6–9.5% [30] | Median width rule, 100 Z features<br>Sensitive | Conditional correlation of finite Fourier feature maps. |
| [RCoT with 25 conditioning features (causal-learn Python port)](rcot.md#rcot-causal-learn-rff25)<br>Continuous | [Linear d ≥ 20 7.15–76.80%](../../results/paired-grid/README.md) [6]<br>[Four designs 8.13–81.25%](../../results/budget-scale/README.md) [4]<br>[Shared parent 6.80–10.00%](../../results/shared-parent/README.md) [4] | Standalone 7.5–95.2% [4] | — | Median width rule, 25 Z features<br>Sensitive | Conditional correlation of finite Fourier feature maps. |
| [FFCI (Tetrad)](ffci.md#ffci-tetrad)<br>Continuous, Categorical, Mixed | [Mixed 3.8–5.4%](#mixed-covariates) [3]<br>[Paired 5.90–71.10%](#linear-nulls-under-both-signs) [10] | Standalone 0.6–100.0% [12] | Network 2.6–67.2% [29/30 eligible] (all orders)<br>Orders 1–2 2.6–67.2% [29/30 eligible]<br>Connected 0.0–67.2% [25/30 cells]<br>Designed 2.4–40.3% [20] | Tetrad defaults with 10 XY and 100 Z features, ridge multiplier 1, categorical indicators<br>Limited comparison | Fourier feature residual cross-covariance with a Gamma reference. Tetrad uses a continuous delegate for all-continuous queries. |
| [MRCIT (author)](mrcit.md#mrcit-author)<br>Continuous, Categorical, Mixed | — | Standalone 3.8–100.0% [7] | — | Author settings with 100 Z features and 10 XY features, no downsampling<br>Unmeasured | Fourier-feature residualization with native biweight preprocessing, one-hot encoding, and LPB4/HBE. |
| [MixCIT analytic (Section 4.2 reference)](mixcit.md#mixcit-analytic)<br>Mixed | — | Standalone 0.0–16.9% [2/5 eligible] | — | Automatic neighborhood size and polynomial degree, RBF or equality outcome kernel<br>Unmeasured | Local polynomial fits with exact nominal matching and an analytic overlap-variance reference. |
| [BLITZ (author)](blitz.md#blitz-author)<br>Continuous | — | Standalone 5.0–6.9% [2] | — | Author defaults with internal out-of-bag node-size selection<br>Unmeasured | Polynomial residualization and shallow tree features with an LPB4/HBE reference. |
| [CMIknn with local permutation](cmiknn.md#cmiknn-tigramite)<br>Continuous | — | Standalone 8.5–10.5% [3] | — | Estimation fraction 0.2, five shuffle neighbors, 199 permutations<br>Unmeasured | Rank-based nearest-neighbor conditional mutual information with local permutations |
| [CMIknnMixed with local permutation](cmiknnmixed.md#cmiknn-mixed)<br>Mixed | — | Standalone 1.9–8.8% [4] | — | MSinf, estimation fraction 0.2, five shuffle neighbors, 199 permutations<br>Unmeasured | Nearest-neighbor conditional mutual information with mixed-type distances and local permutations |
| [Conditional distance covariance](conditional-distance-covariance.md#cdcsis-author)<br>Continuous | — | Standalone 5.6–18.1% [2] | — | Package Gaussian bandwidth rule and 99 bootstrap draws<br>Unmeasured | Distance-covariance V-statistic with kernel smoothing in continuous Z and a local bootstrap |
| [CRT with fitted linear Gaussian X\|Z](crt.md#crt-gaussian)<br>Continuous, Mixed | — | Standalone 4.2–11.0% [6] | — | Half-split Gaussian fit, 199 draws<br>Limited comparison | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with locally estimated continuous conditional density](crt.md#crt-local-kde)<br>Continuous, Mixed | [Four designs 8.13–15.63%](../../results/budget-scale/README.md) [4]<br>[Shared parent 8.00–46.70%](../../results/shared-parent/README.md) [4] | Standalone 4.5–12.0% [7] | — | Half-split local KDE, 199 draws<br>Four neighborhood settings | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with locally estimated binary conditional law](crt.md#crt-local-binary)<br>Mixed (endpoint-order study) | — | [Binary X, 4.7%](../../results/endpoint-order/summary.csv) [1]<br>Outside the grades | — | Half-split local Bernoulli fit, 199 draws<br>Limited comparison | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CRT with known X\|Z](crt.md#crt-oracle)<br>Continuous, Mixed | — | Standalone 1.9–6.2% [10] | — | Known conditional law, 199 draws<br>Unmeasured | Resample X from its conditional law given Z, with known or fitted conditional samplers |
| [CIml symmetric (author)](ciml.md#ciml-author)<br>Continuous, Mixed | — | Standalone 1.2–8.1% [3] | — | Author model and preprocessing grid, 1,000 swaps per fold, 10 folds through n = 1,000<br>Unmeasured | Cross-validated machine-learning predictions with prediction swaps and directional p-value combination |

## Historical power grades

Only [two of 29 grades](../../results/rating-stability/README.md) met the repeat and design count thresholds and survived every single-design omission. Use these grades to examine the sensitivity of the earlier standalone and network results. The shared panels above and the [larger graph study](../../results/large-graphs/README.md) are separate evaluations.

**Removing the size screen changes 13 of 29 overall power grades**, including all 4 Weak grades. [CMIknnMixed](cmiknnmixed.md) gains enough comparisons for a first grade. Calibrating power in this benchmark requires simulated reference nulls. [Rating rules](#how-to-read-the-ratings)

**Calibrated power.** *With screen* requires an observed Type I error after calibration of 2.5–7.5%. *No screen* keeps complete results regardless of this rate. Brackets count eligible comparisons. Removing the screen can add alternatives. The reference median can change even if a test keeps the same comparisons. A bold *No screen* grade differs from the screened grade. [How the screen affects coverage](../../results/size-selection/README.md) · [Grades and counts](../../results/size-selection/grades.csv)

**Unstable grade** means the screened power grade failed at least one of two descriptive checks. A passing grade draws on at least two designs, repeats in at least 80% of resamples and survives every single-design omission. Use [power on shared conditions](../../results/common-panel-power/README.md) when comparing tests. We checked stability only for grades with the size screen.

**Repeat** shows how often the original rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage describes stability within the sampled designs.

**Screened power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

| Configuration | Historical power grades |
| --- | --- |
| [Fisher Z partial correlation](fisher-z.md#fisher-z) | **Unstable grade** · With screen · Variable [26]<br>91.85% repeat<br>1/6 changed<br>No screen · Variable [28] · Stability untested |
| [GCM with OLS](gcm.md#gcm-linear) | **Passed both checks** · With screen · Standard [15]<br>100.00% repeat<br>3/3 same<br>No screen · Standard [15] · Stability untested |
| [GCM with Gaussian kernel ridge](gcm.md#gcm-krr) | **Unstable grade** · With screen · Variable [10]<br>97.30% repeat<br>1/2 changed<br>No screen · Variable [16] · Stability untested |
| [GCM with Gaussian kernel ridge, lower penalty](gcm.md#gcm-krr-low-ridge) | **Unstable grade** · With screen · Variable [8]<br>93.25% repeat<br>1/2 changed<br>No screen · Variable [8] · Stability untested |
| [WGCM fixed weights with GAM nuisance fits](wgcm.md#wgcm-gam-author) | **Unstable grade** · With screen · Standard [10] †<br>72.30% repeat<br>1/2 changed<br>No screen · Standard [10] · Stability untested |
| [GFCM (author)](gfcm.md#gfcm-author) | **Unstable grade** · With screen · Variable [51]<br>82.00% repeat<br>1/14 changed<br>No screen · Variable [60] · Stability untested |
| [Stratified G² with chi-square reference](g2.md#g2-stratified-asymptotic) | **Passed both checks** · With screen · Standard [17]<br>100.00% repeat<br>4/4 same<br>**No screen · Variable [18]** · Stability untested |
| [Stratified G² permutation](g2.md#g2-stratified-perm) | **Unstable grade** · With screen · Standard [2] †<br>7.80% repeat<br>1/1 unrated<br>No screen · Standard [3] · Stability untested |
| [Weighted U-statistic CI (wUCI)](wuci.md#wuci-author) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [Conditional Gaussian LRT (micd)](cg-lrt.md#cg-lrt-micd) | **Unstable grade** · With screen · Standard [2] †<br>17.55% repeat<br>1/1 unrated<br>No screen · Standard [2] · Stability untested |
| [MXM symmetric mixed regressions](mxm.md#mxm-mm) | **Unstable grade** · With screen · Standard [31] †<br>76.65% repeat<br>9/9 same<br>**No screen · Variable [36]** · Stability untested |
| [Degenerate Gaussian LRT (Tetrad)](dg-lrt.md#dg-lrt-tetrad) | **Unstable grade** · With screen · Variable [34]<br>85.60% repeat<br>1/10 changed<br>No screen · Variable [37] · Stability untested |
| [Basis function LRT, order 2 (Tetrad)](bf-lrt.md#bf-lrt-tetrad) | **Unstable grade** · With screen · Variable [19] †<br>36.90% repeat<br>2/7 changed<br>No screen · Variable [22] · Stability untested |
| [KCI with median-bandwidth RBF and gamma null](kci.md#kci-rbf-median) | With screen · Unrated [0]<br>No screen · Unrated [1] |
| [KCI with causal-learn 0.1.4.8](kci.md#kci-causal-learn) | **Unstable grade** · With screen · Variable [12] †<br>68.60% repeat<br>1/2 changed<br>No screen · Variable [16] · Stability untested |
| [KCI with causal-learn 0.1.3.8](kci.md#kci-causal-learn-0138) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [KCI with causal-learn median width](kci.md#kci-causal-learn-median) | **Unstable grade** · With screen · Standard [8] †<br>59.70% repeat<br>1/2 changed<br>No screen · Standard [8] · Stability untested |
| [KCI with causal-learn GP-tuned Z nuisance fits](kci.md#kci-causal-learn-gp) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [Dense KCI with RBF × equality kernels](kci.md#kci-rbf-delta) | **Unstable grade** · With screen · Weak [2] †<br>14.55% repeat<br>2/2 unrated<br>**No screen · Standard [7]** · Stability untested |
| [SplitKCI fixed holdout](splitkci.md#splitkci-fixed) | **Unstable grade** · With screen · Weak [4] †<br>41.90% repeat<br>1/2 changed<br>**No screen · Standard [8]** · Stability untested |
| [SplitKCI fixed holdout with 1999 wild draws](splitkci.md#splitkci-fixed-1999) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [FastKCI (causal-learn 0.1.4.8)](fastkci.md#fastkci-author) | **Unstable grade** · With screen · Weak [2] †<br>41.70% repeat<br>1/1 unrated<br>**No screen · Standard [4]** · Stability untested |
| [SDCIT author implementation (2026 correction revision)](sdcit.md#sdcit-author) | **Unstable grade** · With screen · Standard [8] †<br>53.00% repeat<br>1/2 changed<br>**No screen · Variable [10]** · Stability untested |
| [RCIT (causal-learn Python port)](rcit.md#rcit-causal-learn) | **Unstable grade** · With screen · Standard [8] †<br>65.10% repeat<br>2/2 same<br>No screen · Standard [8] · Stability untested |
| [RCoT (causal-learn Python port)](rcot.md#rcot-causal-learn) | **Unstable grade** · With screen · Variable [29] †<br>64.45% repeat<br>1/5 changed<br>No screen · Variable [29] · Stability untested |
| [RCoT with 25 conditioning features (causal-learn Python port)](rcot.md#rcot-causal-learn-rff25) | **Unstable grade** · With screen · Standard [6] †<br>43.65% repeat<br>1/2 changed<br>**No screen · Variable [8]** · Stability untested |
| [FFCI (Tetrad)](ffci.md#ffci-tetrad) | **Unstable grade** · With screen · Standard [30] †<br>31.10% repeat<br>10/10 same<br>**No screen · Variable [40]** · Stability untested |
| [MRCIT (author)](mrcit.md#mrcit-author) | **Unstable grade** · With screen · Standard [5] †<br>60.50% repeat<br>4/4 same<br>**No screen · Variable [7]** · Stability untested |
| [MixCIT analytic (Section 4.2 reference)](mixcit.md#mixcit-analytic) | With screen · Unrated [1]<br>No screen · Unrated [1] |
| [BLITZ (author)](blitz.md#blitz-author) | **Unstable grade** · With screen · Standard [4] †<br>61.50% repeat<br>1/2 changed<br>No screen · Standard [4] · Stability untested |
| [CMIknn with local permutation](cmiknn.md#cmiknn-tigramite) | **Unstable grade** · With screen · Standard [6] †<br>45.90% repeat<br>1/2 changed<br>No screen · Standard [6] · Stability untested |
| [CMIknnMixed with local permutation](cmiknnmixed.md#cmiknn-mixed) | With screen · Unrated [1]<br>No screen · Standard [4] · Stability untested |
| [Conditional distance covariance](conditional-distance-covariance.md#cdcsis-author) | **Unstable grade** · With screen · Weak [2] †<br>33.10% repeat<br>1/1 unrated<br>**No screen · Variable [4]** · Stability untested |
| [CRT with fitted linear Gaussian X\|Z](crt.md#crt-gaussian) | **Unstable grade** · With screen · Standard [8] †<br>45.00% repeat<br>3/3 same<br>**No screen · Variable [10]** · Stability untested |
| [CRT with locally estimated continuous conditional density](crt.md#crt-local-kde) | **Unstable grade** · With screen · Standard [4] †<br>57.05% repeat<br>2/2 same<br>**No screen · Variable [12]** · Stability untested |
| [CRT with locally estimated binary conditional law](crt.md#crt-local-binary) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [CRT with known X\|Z](crt.md#crt-oracle) | With screen · Unrated [0]<br>No screen · Unrated [0] |
| [CIml symmetric (author)](ciml.md#ciml-author) | **Unstable grade** · With screen · Standard [4] †<br>62.30% repeat<br>1/2 changed<br>**No screen · Variable [6]** · Stability untested |

## How to read the ratings

**Historical native size at 5%.** Method pages retain the original symbols for the earlier standalone and external network studies. ○ means every eligible null estimate was between 2.5% and 7.5%. × flags at least one setting where rejection was at least 10% even if every failed call is counted as a nonrejection, with a pointwise 95% lower interval above 5% among valid answers. △ covers other patterns, including conservative rates. An eligible row has at least 95% completion. A symbol can summarize a single setting. The designed-graph range comes from [fully completed fixed-query trials in the PC-Stable and FCI study](../../results/discovery/recovery.csv).

**Power after calibration.** We compare the same alternative at the same strength, sample size, and query workload within each run. Both rules require complete null and alternative results and at least three eligible method families. The original screen also requires an attained calibrated Type I error from 2.5% to 7.5%. We recompute the reference under each rule as the median of the eligible family medians. Strong and Weak mean the median power difference is at least +10 or at most −10 percentage points. Standard covers the middle. Variable takes precedence when both a gain and a loss reach 10 points across the comparisons. Unrated means fewer than two comparisons. Oracle tests are excluded from the rankings. Relative power can be high when absolute power is low.

**Ties and coverage.** A reference p-value tied with the test p-value counts against rejection. When many values tie at the minimum, the smallest attainable rank can exceed 5%. External networks use pooled reference queries from other draws of the same fitted network. These queries can share observations. The [comparison by calibration rule](power-by-rule.csv) shows grades and comparison counts under inclusive ranks and the original fractional boundary on networks.

Each configuration can receive its rating from a different set of alternatives. For comparisons on the same eligible conditions, see the [network panels under both rules](../../results/networks/rank-calibration/README.md) and [standalone panels](../../results/common-panel-power/README.md).

**Working assumptions and settings.** Read the working-model column for assumptions such as joint Gaussianity, a regression model, or a known conditional law. A Gaussian kernel specifies similarity between observations. The settings column shows choices the benchmark fixes or estimates automatically.

**Sensitivity.** See [which settings we varied](../../results/sensitivity/coverage.md). The labels summarize the evidence for each method. Sensitive or Varies by scenario indicates observed changes across settings. Limited comparison means the guide has a narrow setting or implementation contrast. Unmeasured indicates a lack of controlled tuning evidence in this guide. No tuning refers to the measured configuration.

The rating sources are the [frozen holdout](../../results/holdout-frozen/summary/README.md), [extension](../../results/extension-accuracy/accuracy/README.md), [corrected categorical replay](../../results/extension-categorical/accuracy/README.md), [GFCM/FFCI comparison](../../results/gfcm-ffci/accuracy/README.md), [typed scenarios](../../results/typed-mixed/accuracy/README.md), and [fixed queries from external networks](../../results/networks/README.md). The categorical replay replaces the corresponding extension rows. Matched-null and cross-fitted calibration use simulated reference nulls. Some settings share a generator or samples. The guide uses descriptive thresholds. The result pages provide uncertainty, design details, and additional studies.

[Standalone and original network evidence](evidence.csv) · [Network evidence using inclusive ranks](network-ranks.csv) · [Configuration catalog](../../results/typed-mixed/catalog/README.md) · [Rebuild this guide](../../extension/build_method_profiles.py)
