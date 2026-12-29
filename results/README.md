# Results

[Recent checks and their data sources](../docs/followups.md) · [Detailed tables by research question](../EVIDENCE.md)

## Paired comparisons

| Question | Evidence |
| --- | --- |
| How does power depend on the kind of alternative? | [Direct effects and correlated innovations across 24 settings](shared-parent/direct/README.md) |
| Does the large sign effect replicate on new samples? | [Kernel ridge GCM and Fisher Z with 50 covariates](paired-grid/cv/fresh/README.md) |
| How sensitive is HSIC alone to the threshold grid? | [Smaller thresholds on labeled training graphs](frequency/baseline/lower/README.md) |
| Did changing only the bandwidth on Z improve search? | [A prediction on 48 new graphs](frequency/width-prediction/README.md) |
| Is RCoT competitive at n = 1,024? | [Two feature counts and two thresholds](frequency/large-rcot/README.md) |
| How much did conditioning add after marginal HSIC? | [Three frequencies and threshold selection](frequency/baseline/README.md) · [Monotone effects](frequency/monotone/screen/README.md) |
| Does selecting by pilot adjacency F1 help? | [720 training searches and two rules](frequency/pilot/README.md) |
| How did weighted GCM perform on identical samples? | [Direct effects and correlated innovations](shared-parent/weighted/README.md) |
| Does selection work on new graphs with monotone effects? | [Ten fixed configurations on 72 new DAGs](frequency/monotone/README.md) |
| Do the adjacency results extend to CPDAGs? | [SHD differences for ten settings and two tie priorities](frequency/settings/orientation/README.md) |
| How did GP KCI and kernel ridge GCM compare on the same nonlinear cause? | [Native error, power differences by sign and GP warnings](shared-parent/gp/README.md) |
| Do both endpoints share a nonlinear parent? | [Native rejection, calibrated power by direction and 23 settings](shared-parent/README.md) |
| Do graph results reflect adjustment errors? | [Fixed nulls by order and shared parents](frequency/nulls/README.md) · [Cross-validated GCM in PC-Stable](frequency/cv/README.md) |
| What if each regression chooses its penalty by prediction error? | [Five-fold cross-validation and fixed penalties](paired-grid/cv/README.md) · [Kernel widths and lasso](paired-grid/model/README.md) |
| Does increasing n from 256 to 1,024 help? | [GCM and RCoT on paired nulls](paired-grid/size/README.md) · [PC-Stable on the same 48 graphs](frequency/size/README.md) |
| Can column order change a decision? | [Tetrad FFCI on continuous inputs](sign-defaults/permutation/README.md) |
| Does a choice from one linear null transfer to another? | [Four settings per method](paired-grid/README.md) · [Two high-dimensional nulls](high-dimensional/README.md) |
| Does lower null rejection predict better graph recovery? | [Median KCI, GCM penalties, RCIT and RCoT feature counts](frequency/settings/README.md) |
| Can all collider decisions hold in one graph? | [Incompatible decisions](frequency/orientation/README.md) · [CPDAGs after conflict resolution](frequency/orientation/resolved/README.md) |
| Does changing the KCI configuration alter PC-Stable recovery? | [Matched searches and false edges](frequency/balanced/README.md) |
| Can fixed queries on training graphs select a test for evaluation graphs? | [Ten settings and frequency transfer](frequency/selector/README.md) · [Three procedures at three frequencies](frequency/queries/README.md) · [Marginal HSIC control](frequency/settings/marginal/README.md) |
| Does graph recovery depend on marginal screening? | [Matched thresholds](frequency/shared-alpha/README.md) · [Fisher Z after HSIC](frequency/fisher/README.md) |
| Do collider decisions improve on declaring every candidate a collider? | [Common triples and marginal-only baseline](collider-baselines/README.md) |
| How does GFCM compare with KCI on curved graphs? | [48 paired searches per test](gfcm-graph/README.md) |
| Which direct edges have little residual covariance? | [Estimated signal on 48 graphs](residual-signal/README.md) · [GCM penalty selection](graph-penalty/README.md) |
| How close does each selection rule come to the best observed test? | [Nine fitted networks and query resampling](networks/regret/README.md) · [Sample sizes and five mixed comparators](networks/by-size/README.md) |
| Does the comparison depend on the sine frequency or α? | [KCI and kernel ridge GCM at three frequencies and six thresholds](frequency/README.md) |
| How much does the marginal test affect PC-Stable? | [HSIC at order zero and true edges lost at each step](common-hsic/README.md) |
| What changes with the same tuning budget in datasets? | [Four settings each for KCI, RCoT and kernel ridge GCM](equal-tuning/README.md) |
| How does the sign effect vary with the number of covariates? | [Nine configurations and five dimensions](sign-defaults/README.md) · [Threshold sensitivity](paired-screen/README.md) · [GP fitting at three covariates](gp-sign/README.md) · [KCI cutoff transfer](kci-rank-transfer/README.md) |
| What happens without adjustment on mixed inputs? | [Three marginal controls](mixed-marginal/README.md) |
| Do power grades change with the same number of comparisons? | [Exact counts](grade-counts/README.md) |
| Which network nulls require conditioning to block an open path? | [Marginal dependence, conditioning order and matched controls](networks/adjustment/README.md) |
| Which queries changed the choice on HEALTHCARE? | [Separating the two classes](networks/healthcare-bank/classes/README.md) |
| Does changing the queries change the selected test? | [Oracle queries on HEALTHCARE](networks/healthcare-bank/README.md) |
| What if conservative tests are eligible? | [Size and power across 22 KCI configurations](kci-conservative/README.md) |
| Does one test lead for both directions? | [Paired comparisons against kernel ridge GCM](direction/pairs/README.md) |
| Do fixed queries predict which test will work in PC-Stable? | [Training on the target or other networks](networks/local/README.md) and nine separate target omissions |
| Can the same test look calibrated when adjustment is poor? | [Binary data with 64 strata](binary-sign/README.md) and [all six KCI settings qualifying on the earlier null](kci-screen/README.md) |
| Can a test miss dependence in one direction? | [Positive and negative alternatives](direction/README.md) on the same draws |
| Can a change in the common causes affect Type I error? | [Paired nulls](sign-extension/README.md) and [OLS degrees of freedom](sign-extension/ols.md) |
| Does strong adjacency recovery imply accurate collider decisions? | [Linear and curved graphs](nonlinear-graphs/README.md) and [two ways to use separating sets](collider-rules/README.md) |

[Reproduce network selection and sign comparisons](../docs/selection-replay.md) · [Replay the initial studies](../docs/paired-replay.md) · [Replay the follow-up comparisons](../docs/robustness-replay.md)

[Compare CI tests](../docs/ci-tests/README.md) · [Standalone accuracy](#test-accuracy-and-cost) · [External networks](networks/README.md) · [Time and memory](#time-and-memory) · [Calibration](#calibration) · [PC-Stable and FCI](#causal-discovery)

## Comparing tests on the same data

The [shared Type I error tables](../docs/ci-tests/README.md#native-type-i-error-on-shared-data) compare 11 configurations across three panels. The [power sensitivity analysis](size-selection/README.md) shows which of the 38 earlier configurations changed grade, how often a valid test can miss the size criterion, and what changes when all completed comparisons enter the panel.

## KCI and the choice of data generator

[Paired sign reversal](kci-controls/README.md) shows why near-nominal size in one linear model can be misleading. [Repeated selection](kci-controls/README.md#how-often-did-tuning-choose-the-same-setting) separates uncertainty from tuning and evaluation. For the wider comparison, see [which power grades change when a design is removed](rating-stability/README.md#what-changes-when-one-design-is-omitted).

## Second release

| Question | Results | Evidence |
| --- | --- | --- |
| What happens as irrelevant variables accumulate? | [Native size, calibrated power and paired differences](challenge-v2/README.md) | 20,400 datasets across 17 cases, including three with observed covariates |
| How much do the grades depend on the samples and designs? | [Repeat frequencies and design omissions](rating-stability/README.md) | 2,000 paired resamples of the original 38 configurations |
| Which CI tests recover edges and colliders? | [Depth, density and test selection](large-graphs/README.md) | 36 DAGs with 20, 50 or 100 nodes |
| Does tuning transfer? How fast are concurrent queries? | [Configuration choices, CPU budgets and throughput](budget-scale/README.md) | 67,200 tuning and evaluation calls plus 648 timed calls |

The [evaluation plan](../docs/evaluation-plan-v2.md) fixes the candidate sets. The new standalone and graph results are separate from the original ratings. [Reproduce the comparisons](../docs/reproduction.md#replay-the-second-release) · [Run a new CI test](../docs/add-a-test.md)

## Test accuracy and cost

| What you want to compare | Evidence |
| --- | --- |
| Continuous and approximately Gaussian | [Gaussian baseline](typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear association or tail dependence | [Sign-changing association](extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Dense or sparse categorical strata | [Dense binary strata](extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](extension-categorical/accuracy/README.md#sparse-binary-strata). The replay supplies the corrected permutation G² results for these cases. |
| Mixed endpoint and conditioning types | [Rare categories at fixed n](rare-categories/README.md) · [Continuous–nominal](typed-mixed/accuracy/README.md#continuous-and-nominal-endpoints) · [Continuous–ordinal](typed-mixed/accuracy/README.md#continuous-and-ordinal-endpoints) · [Nominal pair](typed-mixed/accuracy/README.md#nominal-endpoints) · [Continuous endpoints with mixed Z](typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning) |
| A named external network | [Network list and column guide](networks/README.md#compare-tests-by-network) · [Per-test Type I error, power, and completion](networks/methods.csv) |

[Holdout with distinct generators](holdout-frozen/README.md) · [Extension run record](extension-accuracy/README.md) · [GFCM and FFCI comparison](gfcm-ffci/README.md) · [Measurement and uncertainty](../docs/protocol.md#measurement-and-uncertainty)

### Sensitivity to hyperparameters

The [KCI dimension study](kci-dimension/README.md) compares 40 settings and a separate GP pilot, then evaluates five fixed settings on new samples with 100 conditioning variables. [Native Type I error](kci-dimension/size.svg) · [Calibrated power](kci-dimension/power.svg) · [Fresh trials](kci-dimension/replication.csv)

The [tuning overview](sensitivity/coverage.md) distinguishes settings we varied from those we kept fixed across 25 method pages. The [paired sensitivity study](sensitivity/README.md) compares kernel widths, GP fitting, random-feature counts and ridge penalties. The [large-sample check](sensitivity/README.md#random-features-at-1000-observations) compares the authors' R code with the Python port on shared data. The [earlier tuning study](tuning-budget/README.md) evaluated a separate rule for choosing a configuration on development data.

### Time and memory

- [Fresh-worker profiles by input type](typed-mixed/cost/README.md) cover continuous Gaussian, binary, and continuous–nominal inputs.
- [Fresh-worker comparisons and continuous scaling](extension-cost/cost/README.md) cover continuous, categorical, and mixed cases. The scaling comparison uses three sample sizes. [Permutation G² timing](extension-categorical/cost/README.md)
- [Fresh-worker profiles for GFCM and FFCI](gfcm-ffci/cost/README.md) compare these two methods.
- [External network warm profiles](networks/README.md#compare-tests-by-network) report fixed-query and PC-Stable timings and peak worker memory. [Training costs for choosing a test](networks/selection-cost.csv)

The cold tables use fresh workers and record isolation wall time, including process setup and cleanup. For latency in reusable workers, use the timing columns in the corresponding accuracy tables. [Resource measurement](../docs/protocol.md#measurement-and-uncertainty)

## Calibration

| Question | Results |
| --- | --- |
| How does calibration change Type I error and power on external networks? | [Inclusive ranks and fractional rejection at ties](networks/rank-calibration/README.md) · [Per-test results under both rules](networks/rank-calibration/calibration.csv) |
| How much coverage remains when methods share the same conditions? | [Common-panel power comparison and excluded conditions](common-panel-power/README.md) |
| How do mixed-data tests behave on published generators and sawtooth? | [GFCM and Popescu replays, sawtooth factorial, and oracle CRT](mixed-replay/README.md) |
| How much power remains in the FFCI statistic when native p-values tie? | [Independent null ranks on the GFCM spread alternative](mixed-replay/gfcm-cc-ffci-rank/README.md) |
| Why did FFCI reject every null on GFCM CC? | [Residual regression, ridge strength and the Gamma approximation](mixed-replay/gfcm-cc-ffci-factors/README.md) |
| Does the X feature regression also account for the excess rejection on sawtooth? | [Known X feature means with and without the nominal shift](mixed-replay/sawtooth-known-x/README.md) |
| Does the choice of resampled endpoint affect results? | [Endpoint-order comparison](endpoint-order/README.md) |

## Causal discovery

| Comparison | Evidence |
| --- | --- |
| PC-Stable on nine published fitted networks | [Per-test recovery, accuracy, and cost](networks/methods.csv) · [Fitted graph and depth-two oracle](networks/oracle.csv) |
| Choose a CI test for another external network | [Shared training-time limit](networks/budget-replay/README.md) · [Matched fixed queries on MEHRA](networks/matched-bank/README.md) · [Differences by network and sample size](networks/selection.png) |
| Check the effect of the CI cutoff on graph recovery | [Paired PC-Stable searches on MEHRA](networks/mehra-cutoffs/README.md) |
| Choose a CI test across designed simulations | [Selection accuracy, costs, and uncertainty](transfer/README.md) · [Differences by scenario and sample size](transfer/transfer.png) |
| Compare PC-Stable and FCI recovery on designed graphs | [Five sample sizes and 10,560 searches](discovery/README.md) · [Missed collider in mixed data](discovery/README.md#why-did-pc-stable-miss-the-collider) |

Fixed queries compare Type I error and power at specified conditioning orders. Adaptive runs show the recovered graph and the queries reached by each algorithm.

### PC-Stable

- Continuous observations on [Gaussian data](graph-gaussian/README.md) and [Gaussian data matched to the monotone run](graph-gaussian-matched/README.md), with the [monotone-transformed comparison](graph-monotone/README.md).
- [Binary](graph-binary/README.md) and [mixed](graph-mixed/README.md) data. [Binary permutation G² replay](extension-categorical/binary-corrected/README.md)
- [GFCM and FFCI comparisons on monotone, binary, and mixed inputs](gfcm-ffci/graphs/README.md)

### FCI with latent variables

Compare adjacency, arrowhead and other endpoint marks, and exact partial ancestral graph (PAG) recovery under [untransformed observations](fci-identity/README.md) or [monotone transformations](fci-monotone/README.md).

[Configuration catalog](typed-mixed/catalog/README.md) · [Tuning results](tuning-budget/README.md) · [Verification records](verification/README.md) · [Artifact checksums](checksums.sha256) · [Project overview](../README.md)
