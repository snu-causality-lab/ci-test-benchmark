# Conditional independence test benchmark

Use this benchmark to diagnose failures in conditional independence (CI) tests. Compare Type I error, power, completion, time and memory on shared continuous, categorical and mixed data. Check how test choices affect PC-Stable and FCI separately. The fitted-network experiments did not establish a reliable rule for choosing a test on a new network.

[Compare native error rates](docs/ci-tests/README.md#native-type-i-error-on-shared-data) · [Tuning coverage](#which-hyperparameters-did-we-vary) · [Browse 38 configurations](docs/ci-tests/README.md#compare-configurations) · [Find evidence by data type](docs/methods.md#choose-a-ci-test) · [Causal discovery](#causal-discovery-and-test-selection) · [All results](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

## Results at a glance

[![Selected typed-suite scenarios showing Type I error at nominal 5%, Type I error after calibration, and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The three columns per scenario show Type I error at nominal 5%, Type I error after calibration, and power after calibration. We estimate the calibrated cutoff on separate reference null simulations and apply it to the evaluation nulls and alternatives. [All seven scenarios and figure guide](docs/figures/README.md) · [Browse test configurations](results/typed-mixed/catalog/README.md)

**Read the sawtooth zeros with the null rates.** FFCI and MRCIT each rejected all 160 evaluation nulls at nominal 5%. Ties at their p-value floors left even the smallest observed ranks above 5%, so neither test rejected any alternative after calibration. [Check the backend replay](results/typed-mixed/README.md).

## Find results for your data

[Add your own CI test](docs/add-a-test.md) · [Replay the paired nulls and graph searches](docs/reproduction.md#replay-paired-nulls-and-graph-searches) · [Earlier trials](docs/reproduction.md#replay-the-second-release) · [Prespecified evaluation plan](docs/evaluation-plan-v2.md)

For continuous endpoints and mixed covariates, see the [comparison at n = 1,000](results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning). For causal discovery, see [nine fitted networks](results/networks/README.md) and [PC-Stable and FCI recovery](results/README.md#causal-discovery).

| Inputs or priority | Where to look |
| --- | --- |
| Correlated errors or a nonlinear direct effect | [Compare power on the same draws](#when-both-endpoints-share-a-nonlinear-parent) |
| PC-Stable and FCI | [RCoT at n = 1,024](results/frequency/large-rcot/README.md) · [New monotone graphs](results/frequency/monotone/README.md) · [Orientation errors](results/frequency/settings/orientation/README.md) · [FCI on two latent structures](results/discovery/README.md) |
| Binary data and sparse strata | [Stratified G² with two null references, DG LRT and GFCM](results/binary-sign/README.md) |
| Many conditioning variables or weak dependence | [Which settings kept both upper limits below 10%?](results/high-dimensional/README.md) · [17 cases, local alternatives and semi-synthetic data](results/challenge-v2/README.md) |
| Tuning under a time limit or running many queries | [Five tuning grids and throughput at 10,000 and 50,000 observations](results/budget-scale/README.md) |
| Continuous and approximately Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical | [Dense binary strata](results/extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) |
| Mixed or ordinal | [Rare categories at fixed n](results/rare-categories/README.md) · [Choose by the types of X, Y, and the conditioning variables](docs/methods.md#mixed-data) · [Type I error and power](results/typed-mixed/accuracy/README.md) |
| Runtime, memory, or hyperparameters | [Single-CPU profiles](results/README.md#time-and-memory) · [Sensitivity to kernel width, feature count, and ridge](results/sensitivity/README.md) |

## Can a 5% rejection rate hide poor adjustment?

**With 50 covariates, kernel ridge GCM rejected 5.15% of true nulls under near cancellation and 18.15% under reinforcement.** We changed the sign of one coefficient in paired linear Gaussian samples. The two common causes then reinforced each other, raising marginal covariance from .03 to .33. Conditional independence held in both designs.

For each endpoint, [five-fold cross-validation](results/paired-grid/cv/README.md) chose the penalty by prediction error. The simultaneous 95% intervals were 3.93–6.59% and 15.93–20.53%, adjusted across six rates. Fisher Z rejected 4.95% under both signs on the same 2,000 pairs of samples at n = 256. A rate near 5% when the two effects nearly cancel gives limited evidence of adjustment.

**The increase repeated on [2,000 new pairs with new folds](results/paired-grid/cv/fresh/README.md).** At 50 covariates, rejection rose from 5.35% to 17.15%, a paired change of 11.8 percentage points [95% interval 10.3, 13.4]. Fisher Z rejected 4.70% under each sign. We chose this dimension after seeing the original result and fixed the replication before drawing the new samples.

In a [retrospective check](results/paired-grid/cv/fresh/swap/README.md), using the same Y penalty for both signs within each pair left an increase of 12.7 points with the first sign’s choice and 11.8 with the second’s.

[![Native null rejection in near-cancellation and reinforcement designs for eight configurations, including fixed and cross-validated penalties, at 20, 50 and 100 covariates](results/paired-grid/cv/transfer.svg)](results/paired-grid/cv/README.md)

<details>
<summary>What happens when the penalty, regression model or sample size changes?</summary>

**A penalty selected at one dimension can behave differently at another.** In a [separate development study](results/equal-tuning/selection.csv), the rule selected .01 with 20 covariates and .001 with 50 or 100. At 100, the selected .001 gave 9.20% and 14.65%. Transferring .01 from 20 gave [5.20% and 77.75%](results/paired-grid/README.md). These are fixed penalties on the evaluation samples.

**At 100 covariates, prediction-based tuning gave 6.00% and 39.40%.** Only two covariates affect the endpoints. The other 98 are independent noise. The regression used a Gaussian kernel with a median-based width and refitted on the full sample after choosing the penalty.

**Changing the regression model mattered more here.** At 100 covariates, [tuning the Gaussian width as well](results/paired-grid/model/README.md) reduced the reinforcement rate from 39.40% to 34.35%. Including lasso in the candidate set reduced it to 8.05% (simultaneous 95% interval 6.34–10.03%). These sparse linear equations favor lasso. The large error of one kernel ridge setting does not characterize GCM in general.

**More data helped some settings.** At 50 covariates, [increasing n from 256 to 1,024](results/paired-grid/size/README.md) lowered rejection under reinforcement from 8.45% to 6.35% with penalty .001. With .01 it rose from 48.75% to 96.55%. We tested only fixed penalties at the larger size.

</details>

<details>
<summary>Read all plotted values and check what the examples cover</summary>

Each comparison uses the same 2,000 pairs of linear Gaussian samples at n = 256. Entries give the percent of native p-values at or below .05 under near cancellation → reinforcement. We selected these examples after inspecting earlier results.

| Test and setting | 20 covariates | 50 covariates | 100 covariates |
| --- | ---: | ---: | ---: |
| Fisher Z, all covariates | 5.15 → 5.15 | 4.95 → 4.95 | 5.40 → 5.40 |
| Kernel ridge GCM, .001 | 7.30 → 7.55 | 7.05 → 8.45 | 9.20 → 14.65 |
| Kernel ridge GCM, .01 | 4.80 → 14.95 | 4.40 → 48.75 | 5.20 → 77.75 |
| Kernel ridge GCM, separate cross-validation | 4.75 → 10.90 | 5.15 → 18.15 | 6.00 → 39.40 |
| Empirical causal-learn KCI | 19.40 → 20.05 | 7.65 → 10.80 | 0.65 → 7.15 |
| Causal-learn RCoT, 25 features | 8.85 → 30.05 | 7.15 → 64.70 | 7.75 → 76.80 |
| Causal-learn RCoT, 100 features | 18.00 → 18.70 | 19.05 → 27.55 | 20.40 → 48.55 |
| Tetrad FFCI, continuous | 8.20 → 17.70 | 8.90 → 56.70 | 9.20 → 71.10 |

Tetrad used its continuous delegate with native seed 1729. [Permuting the covariate columns](results/sign-defaults/permutation/README.md) moved the 71.10% rate to 73.40% while changing 396 individual decisions. The intervals condition on the native seed. The RCoT rows use the Python port and different seeds across replicates. The [RCoT paper](https://arxiv.org/pdf/1702.03877#page=12) focused on n ≥ 500. See the [larger paired samples](results/paired-grid/size/README.md).

[Original nine configurations](results/sign-defaults/README.md) · [Four settings per method](results/paired-grid/README.md) · [Paired differences for cross-validation](results/paired-grid/cv/contrasts.csv)

</details>

**A small change can still mean high error.** At two or three covariates no change exceeded 0.80 percentage points in the [original nine configurations](results/sign-defaults/README.md). The frequency comparison below conditioned on at most three variables. The high-dimensional sign result does not demonstrate a loss in those searches. Yet with three covariates, empirical KCI and RCoT both rejected more than 10% of nulls under either sign. The [full comparison](docs/ci-tests/README.md#linear-nulls-under-both-signs) holds the two active covariates fixed and adds irrelevant columns.

**Two linear nulls cannot select a test for new data.** With three covariates, [GP-fitted KCI](results/gp-sign/README.md) rejected 5.20% and 4.75%. The benchmark's balanced KCI also passed the 2.5–7.5% screen with 4.85% and 4.75%, yet it rejected 67.0% of [nonlinear shared-parent nulls](results/shared-parent/README.md) at the same sample size and dimension. GP fitting took a median of about 3.4 seconds per call and raised convergence warnings on 2,072 of 4,000 calls.

<details>
<summary>The earlier KCI example and what calibration changed</summary>

**How we chose the KCI example.** A benchmark KCI setting rose from 4.55% to 57.40% at 100 covariates. This balanced configuration [stood out after 12 rejections in 240 nulls](docs/kci-replication-plan.md). It showed the largest change among [six settings](results/kci-screen/README.md) that rejected 2.5–7.5% of the earlier nulls. All six used our dense implementation with ridge 1, three kernel choices and two null approximations. The [registered dense median KCI](docs/ci-tests/kci.md#kci-rbf-median) uses .001, a thousandfold smaller Gram ridge. Its kernels also differ. The causal-learn rows use separate implementations.

**What about conservative settings?** We also tested all 16 below that range. For [15 of the combined 22](results/kci-conservative/README.md), the upper endpoints of the pointwise 95% Wilson intervals were at most 7.5% under both signs. Twelve had at most 0.30% power in either design. Median XY had 25.10% and 61.55% power at innovation correlation +3/16. Its null rejection exceeded 20% in two earlier designs with 20 covariates.

**Can calibration recover power?** In one of the 12 settings, native power was 0.05% and 0.30%. Calibrating on separate null draws from each design gave 50.10% and 61.35%. When we [transferred the cancellation cutoffs](results/kci-rank-transfer/README.md) to reinforcement, 20 of 22 settings rejected at least 15% of nulls.

The GCM ordering depends on the OLS scale. A [degrees-of-freedom diagnostic](results/sign-extension/ols.md) moved the OLS rate to 5.30% in both designs.

[Paired intervals and power](results/sign-extension/README.md) · [All 22 KCI settings](results/kci-conservative/README.md) · [Binary data](results/binary-sign/README.md) · [Reproduction](docs/diagnostics-replay.md)

</details>

## When both endpoints share a nonlinear parent

**Which dependence do you need to detect?** With a common nonlinear cause, the [correlation alternatives](results/shared-parent/README.md) link the two innovations at ρ = ±.20. The [direct alternatives](results/shared-parent/direct/README.md) instead add a sine and cosine of X to the equation for Y with coefficient β = ±.55. Both use n = 256, three covariates and frequency 1.6. The alternatives differ in signal strength as well as shape.

All four power columns use the same independent null calibration for each setting. Rates are percentages. The CPU column gives median milliseconds per evaluation null on one logical CPU. GP nulls ran in a separate batch.

| Method and setting | Native Type I | Calibrated Type I | Corr. +.20 | Corr. −.20 | Direct +.55 | Direct −.55 | CPU (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RCIT, 25 features | 9.1 | 6.3 | 68.2 | 32.2 | 83.4 | 66.6 | 17.12 |
| RCIT, 50 features | 7.8 | 5.5 | 59.6 | 48.8 | 78.8 | 75.6 | 17.85 |
| RCIT, 100 features | 10.0 | 5.7 | 52.4 | 49.0 | 72.2 | 69.2 | 20.27 |
| RCIT, 200 features | 12.5 | 5.7 | 43.6 | 41.6 | 69.0 | 63.6 | 31.45 |
| RCoT, 25 features | 10.0 | 6.0 | 69.8 | 36.8 | 84.8 | 74.6 | 17.06 |
| RCoT, 50 features | 7.6 | 6.7 | 62.4 | 55.2 | 80.2 | 83.6 | 17.71 |
| RCoT, 100 features | 9.7 | 5.7 | 51.8 | 48.4 | 70.2 | 72.8 | 20.20 |
| RCoT, 200 features | 11.7 | 3.8 | 44.4 | 36.0 | 63.8 | 62.4 | 31.33 |
| Kernel ridge GCM, .0001 | 6.0 | 5.8 | 87.6 | 84.0 | 45.4 | 36.6 | 3.50 |
| Kernel ridge GCM, .001 | 9.0 | 6.6 | 91.4 | 70.0 | 57.2 | 23.0 | 3.44 |
| Kernel ridge GCM, .01 | 40.7 | 5.4 | 91.2 | 1.0 | 63.4 | 0.2 | 3.46 |
| Kernel ridge GCM, .1 | 91.7 | 5.7 | 85.0 | 0.0 | 68.2 | 0.0 | 3.43 |
| Kernel ridge GCM, penalty by CV | 9.7 | 5.6 | 90.8 | 63.6 | 53.6 | 18.2 | 22.99 |
| Local KDE CRT, exponent .3 | 42.7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 27.61 |
| Local KDE CRT, exponent .5 | 46.7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 29.10 |
| Local KDE CRT, exponent .7 | 54.7 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 28.96 |
| Local KDE CRT, exponent .9 | 60.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 29.93 |
| KCI, empirical | 14.5 | 6.1 | 50.4 | 44.6 | 90.8 | 87.8 | 74.33 |
| KCI, median on all kernels | 7.1 | 5.6 | 78.0 | 66.8 | 83.8 | 81.4 | 75.13 |
| KCI, median on (X, 0.5Z) and Y | 11.6 | 5.6 | 56.6 | 54.4 | 56.6 | 62.0 | 52.39 |
| KCI, median on Z | 8.4 | 5.5 | 73.8 | 53.8 | 99.4 | 97.8 | 54.48 |
| KCI, balanced | 67.0 | 5.5 | 74.2 | 0.0 | 91.2 | 0.0 | 16.35 |
| KCI, GP fit | 5.2 | 6.4 | 73.8 | 65.4 | 99.4 | 99.0 | 2485.21 |
| Fisher Z, raw | 93.0 | 4.8 | 83.4 | 0.0 | 55.6 | 0.0 | 0.68 |

**The ordering reversed for unweighted GCM.** Kernel ridge GCM .0001 exceeded median KCI by 9.6 and 17.2 percentage points for correlated innovations. For direct effects it trailed by 38.4 and 44.8 points. We picked the two settings after seeing correlation and graph results. [All four paired intervals](results/shared-parent/direct/README.md) exclude zero with correction for four contrasts. That correction leaves the choice of settings unaccounted for. On [4,000 fresh datasets](results/shared-parent/repeat/README.md), all four adjusted intervals again excluded zero with the predicted signs. Calibrated null rejection was 5.8% and 5.9%. At ω = 1.6 in [PC-Stable](results/frequency/selector/README.md), the same two settings gave .563 and .867 in adjacency F1 at α = .05. The graph searches used native p-values and asked different questions.

**Could this experiment predict a change in graph recovery?** With median bandwidth on Z alone, the direct-effect power estimates were 99.4% and 97.8%, compared with 90.8% and 87.8% for empirical KCI. Native null rejection fell from 14.5% to 8.4%. We [published a directional prediction](https://github.com/snu-causality-lab/ci-test-benchmark/blob/00726d718b46b577887b6d010b6ff9d060e17ea7/docs/width-prediction-plan.md) before drawing 48 new graphs. At the same n, frequency and α = .05, [changing the bandwidth only on Z](results/frequency/width-prediction/README.md) increased mean adjacency F1 from .8940 to .9083. The paired difference was +.0144 [95% interval +.0070, +.0216]. The change retained 51 more true edges and 14 more false edges. This checks one prediction within KCI on the same type of equation. In a [retrospective comparison](results/frequency/width-prediction/transfer/README.md), HSIC alone reached .8970 using a threshold selected on earlier graphs. Neither KCI setting showed a clear advantage over that baseline.

**Did weighted GCM close the difference?** [WGCM with additive regression](results/shared-parent/weighted/README.md) rejected 6.3% of evaluation nulls at nominal 5% and 6.6% after calibration. Its calibrated power was 71.6% and 70.4% for correlated innovations and 43.2% and 38.8% for the direct effects. For the latter, both paired intervals against unweighted GCM .0001 included zero. WGCM trailed median KCI by 40.6 and 42.6 percentage points. The WGCM comparison changes the regression model as well as the weights.

**How many features?** RCoT with 50 conditioning features had 80.2% and 83.6% calibrated power for direct effects. With 200 features the corresponding rates were 63.8% and 62.4%. Attained Type I error changed from 6.7% to 3.8%. For GCM, increasing the penalty from .0001 to .1 raised native null rejection from 6.0% to 91.7%.

**What did GP fitting change?** [GP KCI](results/shared-parent/gp/README.md) raised convergence warnings on 2,416 of 3,000 earlier calls and on 751 of 1,000 direct-effect calls. For the latter, calibrated power was 99.4% and 99.0%. A median width on Z alone gave 99.4% and 97.8%, with higher native Type I error (8.4% versus 5.2%). These estimates do not establish equivalence.

**Read power with the attained Type I error.** The local CRT hit its minimum p-value on 146 to 227 of 1,000 reference nulls across four settings. Conservative treatment of ties prevented any calibrated rejection. [Changing how we break ties](results/shared-parent/ties/README.md) shows how much signal remains at this resolution. Balanced KCI rejected 55 of 1,000 evaluation nulls after calibration and none of 500 alternatives with ρ = −.20. These are finite counts. Each calibration uses independent simulations from the matching null, which may be unavailable in practice.

**Implementation matters.** The Python RCIT and RCoT ports recorded a warning category on every call. [Replaying all 96,000 calls](results/shared-parent/README.md#random-feature-warnings) reproduced every p-value exactly and showed only deprecation warnings.

[Both alternatives with paired intervals](results/shared-parent/direct/README.md) · [Original 23 settings](results/shared-parent/README.md) · [Rates and intervals](results/shared-parent/rates.csv) · [Paired differences](results/shared-parent/paired.csv)

## Which hyperparameters did we vary?

Five methods share the same four-setting design. We varied the kernel ridge penalty for GCM, the number of conditioning features for RCIT and RCoT, the neighborhood size for local KDE CRT and bandwidth rules for KCI. Of [25 method pages](results/sensitivity/coverage.md), four more have narrower checks, 13 lack a controlled tuning comparison and three use fixed procedures here. KCI has an additional 40-setting study. The number of settings affects the chance of finding an extreme result.

In a [four-setting comparison](results/sensitivity/coverage.md) at n = 160 on a transformed copula null, RCIT rejected 102, 53, 43 and 160 of 160 datasets with 25, 50, 100 and 200 conditioning features. The corresponding RCoT counts were 130, 59, 57 and 160. More features did not consistently improve size. In the same experiment, the local CRT rejected 12–16 datasets across four neighborhood sizes. The overview also lists the settings we left fixed.

**Equal tuning budgets in datasets.** When KCI, RCoT and kernel ridge GCM each received [four settings and 320 development datasets](results/equal-tuning/README.md) per design, none of the four settings qualified in 11 of 24 comparisons. With the specified fallback, seven choices had native Type I error between 2.5% and 7.5% on separate evaluation draws.

<details>
<summary>Earlier power comparisons, grades and tuning stability</summary>

**Power under opposite effects.** When two covariates entered the means nonlinearly and **dependence came from correlated innovations**, four tests had observed native null rejection at or below 7.5%. Kernel ridge GCM had the highest observed power among them for both positive and negative correlations (84.6% and 79.6%, with 5.4% null rejection). Empirical KCI had 55.0% power in both directions and 5.8% null rejection. The [graph experiment](results/residual-signal/README.md) changes the dependence itself by applying sine and cosine to each parent. With 20 covariates, all six tests exceeded 7.5% native null rejection. After separate null calibration there, kernel ridge GCM led empirical KCI by 29.58 points for positive correlation and trailed it by 10.00 points for negative correlation. [All six tests](results/direction/README.md) · [Paired differences](results/direction/pairs/README.md)

**Power grades depend on which comparisons qualify.** Removing the 2.5–7.5% requirement on observed Type I error after calibration changed **13 of 29** grades, including all four Weak grades. When we [matched the comparison counts](results/grade-counts/README.md) by sampling uniformly from the expanded set, the expected number of changes was 10.26. The guide shows both grading rules. [Why the grades change](results/size-selection/README.md) · [How much individual designs matter](results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

Two controlled comparisons show why the configuration matters. In a sign-switching design, changing only KCI's conditioning bandwidth raised calibrated power from 10.0% to 85.0%. On 500 fresh mixed-conditioning nulls, FFCI rejected all 500 at its default settings. Allowing category-specific slopes and reducing the ridge penalty together cut that count to 27. Each change alone still gave 500 rejections. A second design tested the role of the X feature regression on fresh samples. [KCI bandwidth comparison](results/sensitivity/README.md#which-kci-bandwidth-mattered) · [FFCI on GFCM CC](results/mixed-replay/gfcm-cc-ffci-factors/README.md) · [FFCI on sawtooth data](results/mixed-replay/sawtooth-known-x/README.md)

### When two common causes cancel

The [pairs above](results/sign-defaults/README.md) share the same noise and conditioning variables. Each additional column of Z is independent of the endpoints. The [original 100-covariate study](results/kci-controls/README.md) also includes a control that ignores Z.

**How repeatable was tuning?** In a separate analysis of the earlier 40-setting grid, the rule repeated its original choice in 54.40% of resamples for the curved model with 100 covariates. No candidate qualified in 7.45%. Including the prescribed fallback, mean null rejection reached 15.49%. [How selection and evaluation varied](results/kci-controls/README.md#how-often-did-tuning-choose-the-same-setting)

[All rates, power and paired differences](results/kci-controls/README.md) · [40 KCI settings](results/kci-dimension/README.md) · [Earlier independent replication](results/kci-dimension/README.md#fresh-replication) · [Adding irrelevant covariates](results/challenge-v2/README.md) · [Replay the trials](results/kci-controls/README.md#reproduction)

</details>

## Causal discovery and test selection

In this PC-Stable experiment each parent contributes a sine term with frequency ω and a cosine term. Tests use HSIC at order zero and condition on at most three variables. We compare mean adjacency F1 on 48 simulated 20-node graphs. The results concern [these structural equations](results/frequency/README.md).

**A strong marginal baseline changes the interpretation.** At n = 256 and ω = 1.6, empirical KCI reached .906 mean adjacency F1. [HSIC alone reached .903](results/frequency/baseline/lower/README.md) when we let it choose a smaller threshold. The difference was +.003 [simultaneous 95% interval −.019, +.025]. We find no clear gain over this marginal baseline. Use the high-frequency comparison to diagnose edge losses. It offers little guidance for choosing a CI test.

On 24 labeled training graphs, HSIC chose .0001 after we extended its grid below .01. On the other 48 graphs this reduced false edges from 432 to 134 and increased missed true edges from 36 to 150. This retrospective check gave HSIC more candidates and kept the six original thresholds for the other procedures. At ω = .4 and .8 both empirical KCI and GCM .001 still improved on HSIC. A high skeleton F1 alone cannot show that a procedure adjusts for common causes.

**How did RCoT change with sample size?** At ω = 1.6 and a shared α = .05, both RCoT settings fell below the marginal screen at 256 observations and exceeded it at 1,024. Each larger sample includes the first 256 observations. Entries are mean adjacency F1 on the same 48 DAGs.

| Observations | HSIC only | RCoT 25 | RCoT 100 | GCM .001 | Empirical KCI |
| ---: | ---: | ---: | ---: | ---: | ---: |
| [256](results/frequency/baseline/README.md) | .754 | .689 | .686 | .561 | .897 |
| [1,024](results/frequency/large-rcot/README.md) | .654 | .919 | .925 | .767 | .979 |

At n = 1,024, RCoT with 100 features trailed empirical KCI by .055 [simultaneous 95% interval .038, .071]. Their median CPU times per search were 51.6 and 1,943 seconds. The simultaneous intervals for 25 versus 100 features spanned zero at both thresholds. [All 576 RCoT spot checks](results/frequency/large-rcot/README.md#costs-and-checks) reproduced the decisions and emitted only deprecation warnings. Searches ran in separate batches on one logical CPU per worker. In a [separate comparison](results/frequency/large-rcot/selected/README.md), tuning HSIC on labeled training graphs raised its F1 to .9459 when numerical zeros alone could select edges and .9171 on the positive grid. The ranking depends on the thresholds and numerical precision.

**What did conditioning add at a shared threshold?** At n = 256 and ω = 1.6, [stopping after marginal HSIC](results/frequency/baseline/README.md) gave mean adjacency F1 of .754 at α = .05. All three kernel ridge GCM settings and both feature counts for each Python port of RCIT and RCoT scored lower at the same threshold. These are repeated settings of three procedures. All three KCI settings scored higher. On [separate graphs with tanh effects](results/frequency/monotone/screen/README.md), all ten improved on HSIC by .156 to .289. The graphs and equations both changed.

<details>
<summary>Compare the original six thresholds and two fixed median settings</summary>

**What if we give all three procedures the same six thresholds?** We chose α separately on 24 labeled training graphs and evaluated on the other 48. At ω = 1.6, HSIC selected .01 and reached .855. This was the smallest threshold on the original grid. The table shows differences in mean adjacency F1 from that baseline with simultaneous 95% intervals.

| Procedure | α | F1 | Difference from HSIC on the original grid |
| --- | --- | ---: | ---: |
| Empirical KCI | Selected .10 | .906 | +.052 [+.025, +.078] |
| Kernel ridge GCM .001 | Selected .30 | .629 | −.225 [−.267, −.183] |
| Median KCI | Fixed .05 | .867 | +.013 [−.014, +.040] |
| Median KCI | Fixed .10 | .882 | +.027 [−.001, +.055] |

Only empirical KCI and GCM .001 had training searches at all six thresholds among the ten settings. At a shared .01 the empirical KCI gain was .001 [−.025, +.026]. See [all ten settings and the shared-threshold comparisons](results/frequency/baseline/README.md#which-settings-fell-below-hsic).

</details>

**Orientation is a separate problem.** In [1,336 of 1,344 matched searches](results/frequency/orientation/README.md), the recorded collider decisions required opposite directions on at least one edge. No KCI and GCM pair gave two valid completed partially directed acyclic graphs (CPDAGs) when every decision had to hold. With the final skeleton fixed, [marginal HSIC decisions alone](results/frequency/orientation/README.md#which-decisions-conflict) support such a conflict in 1,323 searches. This problem cannot be attributed solely to the choice of conditional test. The comparisons below concern skeletons. [Resolving conflicts](results/frequency/orientation/resolved/README.md) changed the interpretation of the balanced KCI comparison.

**Which bandwidth changed?** The [prediction on new graphs](results/frequency/width-prediction/README.md) changed only the kernel on Z. The earlier ten settings used either empirical widths or median widths on all kernels in the causal-learn comparison. They omitted the hybrid. Comparisons at a fixed α between two widths do not measure gains over a separately tuned marginal screen.

**A lower null rejection rate did not reliably predict higher adjacency F1.** In [ten matched settings](results/frequency/settings/README.md), median KCI rejected 140 fewer of 5,141 fixed nulls than empirical KCI at each of two frequencies. At α = .10, median minus empirical F1 was +.060 [+.042, +.078] at ω = .4 and −.024 [−.042, −.006] at ω = 1.6. The approximate 95% intervals cover all 20 paired F1 differences. The eight RCIT and RCoT intervals comparing 25 with 100 conditioning features all included zero.

<details>
<summary>Fixed nulls, marginal screening and common parents</summary>

**How many null pairs showed detectable marginal dependence?** At α = .05, [HSIC without conditioning](results/frequency/settings/marginal/README.md) flagged 562 of 5,141 pairs at ω = .4 and 743 at 1.6. Among those 743, median KCI rejected 74 conditional nulls and empirical KCI rejected 152. This subset depends on the observations. Its rejection rates describe what happened after marginal screening.

**Higher adjacency F1 can coexist with severe overrejection.** At ω = 1.6, two KCI configurations had higher adjacency F1 than fixed-penalty GCM on the matched grid below. Yet balanced KCI rejected 58 of 90 graph-defined nulls with three conditioning variables and a common parent at n = 256. Empirical KCI rejected 9. A high F1 alone gives no assurance of Type I error control.

The [fixed nulls](results/frequency/nulls/README.md) were chosen by d-separation in the true graphs before testing the data. Entries show rejections at .05. The common-parent subsets are included in the totals.

| Conditioning variables | Null queries | Balanced KCI | Empirical KCI | GCM .001 | GCM with CV | Fisher Z |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2, all | 1,785 | 229 | 154 | 108 | 89 | 264 |
| 2, common parent | 290 | 146 | 24 | 30 | 13 | 193 |
| 3, all | 916 | 95 | 98 | 74 | 67 | 109 |
| 3, common parent | 90 | 58 | 9 | 29 | 20 | 61 |

**Among the 90 common-parent queries from 27 graphs**, balanced minus empirical KCI was +54.4 percentage points [simultaneous 95% interval +38.4, +70.5]. Among the other 826 queries, balanced KCI rejected 37 and empirical KCI rejected 89. Over all 916 queries the difference was −0.3 points [−4.6, +4.0].

The [queries reached during search](results/frequency/balanced/README.md#high-frequency-null-rejections-and-precision) depend on earlier decisions. The [standalone experiment](results/shared-parent/README.md) isolates a common parent using fresh data.

</details>

<details>
<summary>Threshold selection, Fisher Z and the original empirical KCI comparison</summary>

**With thresholds selected on training graphs at n = 256.** We generated 20-variable graphs with each parent entering through a sine and a cosine. Varying only the sine frequency ω kept the same graphs, edge weights and innovations. All three procedures used HSIC for marginal tests. We chose α separately for each method and frequency on 24 training graphs, then compared adjacency F1 on 48 evaluation graphs. Intervals repeat selection.

| ω | Empirical KCI | Kernel ridge GCM | Fisher Z | Empirical KCI minus GCM [95% interval] |
| ---: | ---: | ---: | ---: | ---: |
| 0.4 | .832 | .869 | .866 | −.037 [−.050, −.013] |
| 0.8 | .912 | .903 | .879 | +.009 [−.005, +.021] |
| 1.6 | .906 | .629 | .574 | +.277 [+.256, +.300] |

At 1.6 the .277 KCI advantage over GCM coincides with GCM falling .274 below the [expanded HSIC baseline](results/frequency/baseline/lower/README.md). The KCI–GCM contrast cannot establish a benefit from conditional testing.

**Fisher Z was competitive at the lowest frequency.** GCM led [Fisher Z after HSIC](results/frequency/fisher/README.md) by .004 [−.007, +.028] at ω = 0.4. That leaves the ordering uncertain. Both KCI and GCM led Fisher Z at 0.8. At 1.6, KCI led Fisher Z by .333 [+.305, +.352]. KCI and Fisher Z chose α = .10 throughout. GCM chose .20, .10 and .30.

These are whole procedures. Different thresholds also change which edges survive the initial HSIC tests. [Holding α at .10 for both](results/frequency/shared-alpha/README.md) gave differences of −.029, +.009 and +.297. The two outer intervals excluded zero even after accounting for all 18 fixed comparisons. At ω = 0.4 and α = .05 the interval included zero. At .01, the point estimate favored KCI (+.018), with a pointwise interval excluding zero and a simultaneous interval including it. [2,592 KCI and GCM searches](results/frequency/README.md) · [1,296 Fisher Z searches](results/frequency/fisher/README.md) · [Fixed thresholds, cost and collider recovery](results/frequency/README.md#costs-and-collider-decisions)

</details>

**A change of KCI configuration reversed the comparison with GCM at n = 256, ω = 0.4 and α = .10.** We fixed the search threshold for all methods, used HSIC for marginal tests and varied the conditional test on the same 48 evaluation graphs. Each column gives the difference in mean adjacency F1 from kernel ridge GCM. The approximate 95% simultaneous intervals cover [all 24 pairwise comparisons](results/frequency/balanced/README.md) among the three procedures. Balanced KCI changes several implementation choices together, including how Z enters the joint kernel, the conditioning bandwidth and the ridge.

| n | ω | α | Empirical KCI − GCM | Balanced KCI − GCM |
| ---: | ---: | ---: | ---: | ---: |
| 256 | 0.4 | .05 | −.016 [−.043, +.011] | +.047 [+.029, +.066] |
| 256 | 0.4 | .10 | −.029 [−.053, −.005] | +.027 [+.008, +.046] |
| 256 | 1.6 | .05 | +.336 [+.296, +.376] | +.293 [+.254, +.332] |
| 256 | 1.6 | .10 | +.297 [+.262, +.332] | +.239 [+.206, +.272] |
| 1,024 | 0.4 | .05 | −.010 [−.019, −.001] | −.010 [−.018, −.002] |
| 1,024 | 0.4 | .10 | −.018 [−.030, −.007] | −.021 [−.035, −.008] |
| 1,024 | 1.6 | .05 | +.212 [+.187, +.237] | +.142 [+.119, +.165] |
| 1,024 | 1.6 | .10 | +.190 [+.166, +.214] | +.111 [+.090, +.132] |

**What if GCM chooses its own penalty?** At n = 256 and ω = 0.4, [five-fold cross-validation](results/frequency/cv/README.md) improved mean adjacency F1 over penalty .001 by .012 at α = .05 and .010 at α = .10. Balanced KCI still led cross-validated GCM by .036 [.020, .051] and .017 [.002, .033], respectively, with simultaneous intervals over 12 comparisons. At 1.6 the differences between GCM settings were smaller and their intervals included zero. These contrasts cover two configurations per test. [Additional searches at n = 256](results/frequency/settings/README.md) included median KCI and GCM with penalty .0001. At ω = .4 and α = .10, median KCI had the highest observed adjacency F1 of the ten settings (.893), exceeding GCM .001 by .031 [.014, .048]. We did not run GP-fitted KCI in these searches.

**What drove F1?** At n = 1,024 and ω = 0.4, fixed GCM led the two KCI settings tested, empirical and balanced, at both thresholds. Median KCI was absent at this sample size. At α = .05, GCM retained fewer true edges than either comparator but left only 19 false edges, compared with 55 for empirical and 62 for balanced KCI. The searches tested a valid separator on [19, 54 and 61](results/frequency/balanced/false.csv) of those false edges, respectively. At [n = 256 under the same frequency and threshold](results/frequency/settings/search.csv), median KCI retained 34 false edges, empirical 55 and balanced 49. The queries depend on earlier decisions. Standalone linear null rejection cannot explain these counts by itself.

### From adjacencies to edge directions

**What if every search must return a CPDAG?** We kept the estimated adjacencies and chose a vertex order that greedily minimizes disagreement with the original collider decisions. At n = 1,024, ω = 1.6 and α = .10, empirical KCI reduced mean CPDAG structural Hamming distance (SHD) from 20.00 edits per graph for fixed GCM to 12.48. The difference was −7.52 [−9.93, −5.11], or −7.69 [−10.04, −5.33] with tie priority reversed. Under the primary rule, balanced KCI made 4.65 fewer adjacency errors and 4.90 more orientation errors per graph than fixed GCM. Its SHD difference was unresolved under both priorities at +0.25 [−2.33, +2.83] and +0.04 [−2.30, +2.39]. The approximate 95% intervals cover [all 72 SHD comparisons under this rule](results/frequency/orientation/resolved/README.md).

**Did the F1 reversal at ω = .4 extend to CPDAG error?** At n = 256 and α = .10, the answer remains uncertain. Relative to fixed GCM .001, the mean SHD differences were +.77 for empirical KCI, −1.52 for balanced KCI and −1.63 for median KCI. All three simultaneous intervals included zero with either tie priority. For median KCI the intervals were [−3.46, +.21] and [−3.32, +.28]. Median KCI did reduce SHD relative to empirical KCI under both priorities. These [64 comparisons across ten settings](results/frequency/settings/orientation/README.md) use a separate multiplicity adjustment.

**Costs and collider recovery.** At n = 1,024, ω = 1.6 and α = .10, balanced KCI led GCM by .111 in adjacency F1 but trailed by .049 in collider F1. Median process CPU time per search was [764 seconds for balanced KCI, 2,110 for empirical KCI and 66 for GCM](results/frequency/balanced/fixed.csv). Node load differed across experiments. The [sample-size comparison](results/frequency/size/README.md) traces the true edges GCM lost.

### Choosing a setting on training graphs

**When labeled graphs from the same mechanism are available**, [selecting by pilot PC-Stable F1](results/frequency/pilot/README.md) chose balanced KCI at ω = .4, empirical KCI at 1.6 and cross-validated GCM on the tanh graphs. At α = .05 these choices reached the highest observed evaluation F1 among the ten candidates in each setting. They repeated in 93.3%, 99.05% and 90.775% of resamples.

Both selection rules chose the same settings on the sine graphs. On tanh graphs the pilot gained .0131 F1 over fixed queries [paired 95% interval .0000, .0231]. Pilot training used 444,575 calls across three mechanisms, compared with 99,210 fixed questions counting each configuration separately. We designed this comparison after seeing the evaluation results. It leaves performance on a new population uncertain.

**A high fixed-query score can conceal a failure to adjust.** At ω = 1.6 and α = .05, [HSIC ignoring Z](results/frequency/baseline/README.md) had 92.0% balanced accuracy on the fixed evaluation questions. It found 98.6% of direct edges but rejected 14.6% of conditional nulls, averaging within graph first. On the tanh graphs, [fixed training recall](results/frequency/monotone/screen/README.md) spanned 96.5–98.9% across the ten settings. Recall after adaptive search on separate graphs spanned 69.9–91.1%.

**A stable choice can still miss the target.** On [72 new DAGs with monotone effects](results/frequency/monotone/README.md) we froze the ten candidates and the selection rule before simulation. Balanced accuracy on fixed queries from 24 training graphs chose median KCI. It repeated in 85% of resamples. On 48 separate graphs its mean adjacency F1 was .9323, compared with .9453 for cross-validated GCM. The shortfall from the highest observed mean was .0131 [pointwise 95% interval .0018, .0242]. The estimate exceeded the .01 target and the interval spanned it. With 25 versus 100 conditioning features, mean F1 was .826 versus .812 for RCIT and .873 versus .860 for RCoT. These results concern additive hyperbolic tangent effects, n = 256 and α = .05.

**Earlier sine and cosine simulations.** At n = 256 and α = .05 we used fixed nulls and direct edges from 24 training graphs to choose among [ten configurations](results/frequency/selector/README.md). Balanced KCI at ω = .4 and empirical KCI at 1.6 each matched the highest observed mean F1 on 48 evaluation graphs. Only 69.7% and 66.4% of resamples repeated those choices. Applying the choice from .4 at 1.6 cost .043 in F1 relative to the highest mean there. In the other direction it cost .063. The experiment was designed after inspecting the graph results.

**The candidates matter.** We also selected among empirical KCI, kernel ridge GCM and Fisher Z by balanced accuracy on [queries defined by the 24 training DAGs](results/frequency/queries/README.md). At n = 256 and α = .05, the selection matched the highest observed evaluation F1 among those three at ω = 0.8 and 1.6. At 0.4 it selected GCM (.824) over Fisher Z (.843). The paired shortfall was .018 [0, .029], exceeding the .01 target in the point estimate. At 0.8, resampling the training graphs selected KCI only 55.7% of the time. This retrospective comparison does not establish a general selection rule.

<details>
<summary>First-step screening and residual covariance on the original curved graphs</summary>

**How much depends on the first step of PC-Stable?** On 48 curved evaluation graphs, [using the same HSIC test for every marginal query](results/common-hsic/README.md) raised kernel ridge GCM's adjacency F1 from .563 to .609. KCI already used HSIC and scored .906. At α = .10, the upper boundary of the original grid, the difference was .297 [95% interval .275, .320]. GCM lost only 9 of 1,418 true edges at the first step with HSIC, then lost 694 when conditioning on one variable. KCI lost 9 and 59. Of GCM's 426 original first-step misses, [420 moved to the next step](results/common-hsic/README.md#which-edges-changed) and six still failed immediately. The main gain was fewer false edges (300 to 129).

**Why does the standalone comparison look different?** GCM targets residual covariance. In the graphs, a direct nonlinear edge can carry little of it. On new draws, [547 of GCM’s 694 stopping queries](results/residual-signal/README.md) had an estimated standardized signal below 2 in absolute value. The same held for 100 of 714 first queries on true edges that survived that step. These groups depend on the original search. [Selecting the GCM penalty](results/graph-penalty/README.md) on 24 training graphs changed evaluation F1 from .609 to .613.

</details>

**Comparisons with other tests at ω = 1.6.** On the original [paired 20-variable graphs](results/nonlinear-graphs/README.md), KCI led normal-score Fisher Z on curved equations (.906 versus .504 adjacency F1). With linear equations the order reversed (.750 versus .802). On the curved graphs the median search took 35.83 and 0.27 seconds, respectively. [GFCM at the same threshold](results/gfcm-graph/README.md) reached .728 in 17.17 seconds. Stopping after the initial HSIC tests gave .677.

**Collider decisions tell a different story.** On KCI's estimated skeletons, calling every candidate a collider already gave mean F1 of .337. The first separating set raised it to .377. On [369 triples where all six original methods got the local skeleton right](results/collider-baselines/README.md), KCI correctly classified 48.2%, kernel ridge GCM 54.7% and declaring no colliders 62.6%. Balanced accuracy was 58.4%, 63.0% and 50.0%, respectively. This intersection covered only 9.2% of the true unshielded triples. [Precision and recall under majority voting](results/collider-rules/README.md)

### Transfer across fitted networks

**What do the nine fitted networks establish?** The [continuous networks](results/networks/README.md) are all linear Gaussian. Their four candidates omit KCI and kernel ridge GCM, so these networks provide no external check on the nonlinear ordering above. All nine networks use simulated observations from fitted models.

**Which nulls require adjustment?** Among 92 fixed null queries, 68 had a nonempty conditioning set. Only [24 required conditioning to block a path](results/networks/adjustment/README.md) in the generating graph. Three networks supplied 20 of those 24. The three linear Gaussian networks supplied two. GFCM covered all 24 questions and rejected 556 of 5,760 nulls (9.7%). A paired permutation control that ignored the conditioning variables rejected 3,127 (54.3%). On the other 44 conditional nulls the control rejected 5.1%. These questions recur across sample sizes and draws. The method panels cover different networks.

**When did pilot searches help?** Compared with fixed tests by data type, selecting by PC-Stable F1 on two peer networks gained 1.34 / 1.20 points across 45 cells. [Four cells](results/networks/by-size/README.md) accounted for more than the full gain. At n = 100 and 250 on SANGIOVESE and MEHRA the pilot picked MXM MM over GFCM. In the other 41 cells it averaged −0.51 / −0.58. At n ≥ 500 even the direction depended on the mixed comparator. Pilot training took 10.5 times the summed worker time of peer queries in the primary split.

<details>
<summary>How much does the fixed query set matter on HEALTHCARE?</summary>

**How much does the query set matter?** On HEALTHCARE, the mixed-data comparator GFCM had the highest adjacency F1 in nine of ten evaluation cells. The original 16 labeled queries often selected another test. On MEHRA the same comparator trailed the best observed test by 12.87 and 15.07 points on average. The [nine-network comparison](results/networks/regret/README.md) reports each rule’s shortfall and resamples queries as well as simulated draws. Entries show mean adjacency F1 differences from the default, in points on a 0–100 scale. Each pair reverses the training and evaluation halves.

| Training data for fixed queries | All nine targets | HEALTHCARE alone | Other eight targets |
| --- | ---: | ---: | ---: |
| Two other networks of the same type | −1.10 / −0.96 | −8.54 / −10.73 | −0.17 / +0.26 |
| Target network | +0.15 / −0.33 | −9.10 / −11.90 | +1.31 / +1.11 |

With 2,000 alternative HEALTHCARE query sets matched by class and order, the target-trained rule’s mean difference across all nine became **+0.84 / +0.57** points. These alternatives use knowledge of the generating graph. The original example does not establish a general disadvantage for fixed-query selection. [Query sets](results/networks/healthcare-bank/subsets/README.md) · [Results with all 198 queries and a repeated GFCM block](results/networks/healthcare-bank/README.md) · [Paired intervals and omissions](results/networks/local/README.md) · [Costs and defaults](results/networks/README.md#test-selection-for-pc-stable-on-held-out-networks)

</details>

| What you want to know | Results |
| --- | --- |
| How sensitive is HEALTHCARE selection to the queries? | [All 198 oracle queries](results/networks/healthcare-bank/README.md) · [Comparisons with 16 queries](results/networks/healthcare-bank/subsets/README.md) · [Change only one class](results/networks/healthcare-bank/classes/README.md) |
| How does graph recovery vary with sine frequency and α? | [Two tests and six thresholds](results/frequency/README.md) · [Six CI tests on 72 paired DAGs](results/nonlinear-graphs/README.md) |
| Does the best test for finding edges also recover colliders? | [PC-Stable on 20, 50 and 100 variables](results/large-graphs/README.md) |
| How do tests perform on published networks? | [Nine fitted networks and 2,160 simulated datasets](results/networks/README.md) · [Per-test error, power, time, and memory](results/networks/methods.csv) |
| Does calibration change the comparison? | [How ties affect mixed-data coverage](results/networks/rank-calibration/README.md) · [PC-Stable on MEHRA with test-specific cutoffs](results/networks/mehra-cutoffs/README.md) |
| Does a test choice work on a different network? | [Shared recorded training-time limit](results/networks/budget-replay/README.md) · [Matched fixed queries on MEHRA](results/networks/matched-bank/README.md) · [Transfer across designed simulations](results/transfer/README.md) |
| How do the tests affect PC-Stable and FCI? | [Graph recovery across five sample sizes](results/discovery/README.md) · [Other PC-Stable and FCI studies](results/README.md#causal-discovery) |

[Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Implementation checks](docs/implementation.md) · [Reproduction guide](docs/reproduction.md) · [Literature](docs/literature.md)

The SNU Causality Lab led this project and used an AI-driven workflow for development, experiments, and implementation checks.

## Citation

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.19.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.19.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
