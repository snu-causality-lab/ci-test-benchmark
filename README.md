# Conditional independence test benchmark

Use this benchmark to diagnose failures in conditional independence (CI) tests. Compare Type I error, power, completion, time and memory on shared continuous, categorical and mixed data. Check how test choices affect PC-Stable and FCI separately. The fitted-network experiments did not establish a reliable rule for choosing a test on a new network.

[Compare native error rates](docs/ci-tests/README.md#native-type-i-error-on-shared-data) · [Browse 38 configurations](docs/ci-tests/README.md#compare-configurations) · [Find evidence by data type](docs/methods.md#choose-a-ci-test) · [Causal discovery](#causal-discovery-and-test-selection) · [All results](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

## Can a 5% rejection rate hide poor adjustment?

**At n = 256, a kernel ridge GCM setting rejected 5.20% of nulls in one design and 77.75% in another.** Both designs satisfy conditional independence. We changed one coefficient sign so that two common causes reinforced each other instead of nearly cancelling. Marginal covariance rose from .03 to .33. At 100 covariates only two affect the endpoints. The other 98 are independent noise.

[![Native null rejection in near-cancellation and reinforcement designs for eight configurations, including fixed and cross-validated penalties, at 20, 50 and 100 covariates](results/paired-grid/cv/transfer.svg)](results/paired-grid/cv/README.md)

**The penalty matters.** At 100 covariates the benchmark default .001 gave 9.20% and 14.65%. The .01 setting above came from [development data with 20 covariates](results/paired-grid/README.md). We held it fixed at all three dimensions. At each dimension, its 95% simultaneous interval fell within 2.5–7.5% under near cancellation and above 10% under reinforcement. The intervals account for all 72 rates in that grid.

**Prediction error alone did not resolve this problem.** With [five-fold cross-validation](results/paired-grid/cv/README.md) for each regression and full-sample refitting, GCM rose from 5.15% to 18.15% at 50 covariates and from 6.00% to 39.40% at 100. This compares specific regression settings. The sign change leaves ordinary linear residuals unchanged, and Fisher Z gave 5.40% under both signs at 100 covariates.

**More data helped some settings.** At 50 covariates, [increasing n from 256 to 1,024](results/paired-grid/size/README.md) lowered rejection under reinforcement from 8.45% to 6.35% with penalty .001. With .01 it rose from 48.75% to 96.55%. We tested only fixed penalties at the larger size.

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

**For occasional low-dimensional queries.** At three covariates [GP-fitted causal-learn KCI](results/gp-sign/README.md) rejected 5.20% and 4.75% on the same draws. It took about 3.4 seconds per call at the median, versus 46 ms for empirical KCI in a separate run. GP fits gave convergence warnings on 2,072 of 4,000 calls. This follow-up covers only one dimension.

<details>
<summary>The earlier KCI example and what calibration changed</summary>

**How we chose the KCI example.** A benchmark KCI setting rose from 4.55% to 57.40% at 100 covariates. This balanced configuration [stood out after 12 rejections in 240 nulls](docs/kci-replication-plan.md). It showed the largest change among [six settings](results/kci-screen/README.md) that rejected 2.5–7.5% of the earlier nulls. All six used our dense implementation with ridge 1, three kernel choices and two null approximations. The [registered dense median KCI](docs/ci-tests/kci.md#kci-rbf-median) uses .001, a thousandfold smaller Gram ridge. Its kernels also differ. The causal-learn rows use separate implementations.

**What about conservative settings?** We also tested all 16 below that range. For [15 of the combined 22](results/kci-conservative/README.md), the upper endpoints of the pointwise 95% Wilson intervals were at most 7.5% under both signs. Twelve had at most 0.30% power in either design. Median XY had 25.10% and 61.55% power at innovation correlation +3/16. Its null rejection exceeded 20% in two earlier designs with 20 covariates.

**Can calibration recover power?** In one of the 12 settings, native power was 0.05% and 0.30%. Calibrating on separate null draws from each design gave 50.10% and 61.35%. When we [transferred the cancellation cutoffs](results/kci-rank-transfer/README.md) to reinforcement, 20 of 22 settings rejected at least 15% of nulls.

The GCM ordering depends on the OLS scale. A [degrees-of-freedom diagnostic](results/sign-extension/ols.md) moved the OLS rate to 5.30% in both designs.

[Paired intervals and power](results/sign-extension/README.md) · [All 22 KCI settings](results/kci-conservative/README.md) · [Binary data](results/binary-sign/README.md) · [Reproduction](docs/diagnostics-replay.md)

</details>

## Results at a glance

[![Selected typed-suite scenarios showing Type I error at nominal 5%, Type I error after calibration, and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The three columns per scenario show Type I error at nominal 5%, Type I error after calibration, and power after calibration. We estimate the calibrated cutoff on separate reference null simulations and apply it to the evaluation nulls and alternatives. [All seven scenarios and figure guide](docs/figures/README.md) · [Browse test configurations](results/typed-mixed/catalog/README.md)

**Power under opposite effects.** When two covariates entered the means nonlinearly and **dependence came from correlated innovations**, four tests had observed native null rejection at or below 7.5%. Kernel ridge GCM had the highest observed power among them for both positive and negative correlations (84.6% and 79.6%, with 5.4% null rejection). Empirical KCI had 55.0% power in both directions and 5.8% null rejection. The [graph experiment](results/residual-signal/README.md) changes the dependence itself by applying sine and cosine to each parent. With 20 covariates, all six tests exceeded 7.5% native null rejection. After separate null calibration there, kernel ridge GCM led empirical KCI by 29.58 points for positive correlation and trailed it by 10.00 points for negative correlation. [All six tests](results/direction/README.md) · [Paired differences](results/direction/pairs/README.md)

**Power grades depend on which comparisons qualify.** Removing the 2.5–7.5% requirement on observed Type I error after calibration changed **13 of 29** grades, including all four Weak grades. When we [matched the comparison counts](results/grade-counts/README.md) by sampling uniformly from the expanded set, the expected number of changes was 10.26. The guide shows both grading rules. [Why the grades change](results/size-selection/README.md) · [How much individual designs matter](results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

Two controlled comparisons show why the configuration matters. In a sign-switching design, changing only KCI's conditioning bandwidth raised calibrated power from 10.0% to 85.0%. On 500 fresh mixed-conditioning nulls, FFCI rejected all 500 at its default settings. Allowing category-specific slopes and reducing the ridge penalty together cut that count to 27. Each change alone still gave 500 rejections. A second design tested the role of the X feature regression on fresh samples. [KCI bandwidth comparison](results/sensitivity/README.md#which-kci-bandwidth-mattered) · [FFCI on GFCM CC](results/mixed-replay/gfcm-cc-ffci-factors/README.md) · [FFCI on sawtooth data](results/mixed-replay/sawtooth-known-x/README.md)

**Equal tuning budgets in datasets.** When KCI, RCoT and kernel ridge GCM each received [four settings and 320 development datasets](results/equal-tuning/README.md) per design, none of the four settings qualified in 11 of 24 comparisons. With the specified fallback, seven choices had native Type I error between 2.5% and 7.5% on separate evaluation draws.

### When two common causes cancel

The [pairs above](results/sign-defaults/README.md) share the same noise and conditioning variables. Each additional column of Z is independent of the endpoints. The [original 100-covariate study](results/kci-controls/README.md) also includes a control that ignores Z.

**How repeatable was tuning?** In a separate analysis of the earlier 40-setting grid, the rule repeated its original choice in 54.40% of resamples for the curved model with 100 covariates. No candidate qualified in 7.45%. Including the prescribed fallback, mean null rejection reached 15.49%. [How selection and evaluation varied](results/kci-controls/README.md#how-often-did-tuning-choose-the-same-setting)

[All rates, power and paired differences](results/kci-controls/README.md) · [40 KCI settings](results/kci-dimension/README.md) · [Earlier independent replication](results/kci-dimension/README.md#fresh-replication) · [Adding irrelevant covariates](results/challenge-v2/README.md) · [Replay the trials](results/kci-controls/README.md#reproduction)

## Find results for your data

[Add your own CI test](docs/add-a-test.md) · [Replay the paired nulls and graph searches](docs/reproduction.md#replay-paired-nulls-and-graph-searches) · [Earlier trials](docs/reproduction.md#replay-the-second-release) · [Prespecified evaluation plan](docs/evaluation-plan-v2.md)

For continuous endpoints and mixed covariates, see the [comparison at n = 1,000](results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning). For causal discovery, see [nine fitted networks](results/networks/README.md) and [PC-Stable and FCI recovery](results/README.md#causal-discovery).

| Inputs or priority | Where to look |
| --- | --- |
| Binary data and sparse strata | [Stratified G² with two null references, DG LRT and GFCM](results/binary-sign/README.md) |
| Many conditioning variables or weak dependence | [Which settings kept both upper limits below 10%?](results/high-dimensional/README.md) · [17 cases, local alternatives and semi-synthetic data](results/challenge-v2/README.md) |
| Tuning under a time limit or running many queries | [Five tuning grids and throughput at 10,000 and 50,000 observations](results/budget-scale/README.md) |
| Continuous and approximately Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical | [Dense binary strata](results/extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) |
| Mixed or ordinal | [Choose by the types of X, Y, and the conditioning variables](docs/methods.md#mixed-data) · [Type I error and power](results/typed-mixed/accuracy/README.md) |
| Runtime, memory, or hyperparameters | [Single-CPU profiles](results/README.md#time-and-memory) · [Sensitivity to kernel width, feature count, and ridge](results/sensitivity/README.md) |

## Causal discovery and test selection

**At n = 256, the ordering depended on the parent function and α.** We generated 20-variable graphs with each parent entering through a sine and a cosine. Varying only the sine frequency ω kept the same graphs, edge weights and innovations. All three procedures used HSIC for marginal tests. We chose α separately for each method and frequency on 24 training graphs, then compared adjacency F1 on 48 evaluation graphs. Intervals repeat selection.

| ω | Empirical KCI | Kernel ridge GCM | Fisher Z | KCI minus GCM [95% interval] |
| ---: | ---: | ---: | ---: | ---: |
| 0.4 | .832 | .869 | .866 | −.037 [−.050, −.013] |
| 0.8 | .912 | .903 | .879 | +.009 [−.005, +.021] |
| 1.6 | .906 | .629 | .574 | +.277 [+.256, +.300] |

**Fisher Z was competitive at the lowest frequency.** GCM led [Fisher Z after HSIC](results/frequency/fisher/README.md) by .004 [−.007, +.028] at ω = 0.4. That leaves the ordering uncertain. Both KCI and GCM led Fisher Z at 0.8. At 1.6, KCI led Fisher Z by .333 [+.305, +.352]. KCI and Fisher Z chose α = .10 throughout. GCM chose .20, .10 and .30.

These are whole procedures. Different thresholds also change which edges survive the initial HSIC tests. [Holding α at .10 for both](results/frequency/shared-alpha/README.md) gave differences of −.029, +.009 and +.297. The two outer intervals excluded zero even after accounting for all 18 fixed comparisons. At ω = 0.4 and α = .05 the interval included zero. At .01, the point estimate favored KCI (+.018), with a pointwise interval excluding zero and a simultaneous interval including it. [2,592 KCI and GCM searches](results/frequency/README.md) · [1,296 Fisher Z searches](results/frequency/fisher/README.md) · [Fixed thresholds, cost and collider recovery](results/frequency/README.md#costs-and-collider-decisions)

**At n = 1,024, the difference narrowed at the higher frequency.** We added observations to the same 48 evaluation graphs and fixed α for both methods. Entries give mean adjacency F1 for KCI minus GCM. The 95% intervals at n = 1,024 account for the four comparisons.

| ω | α | n = 256 | n = 1,024 [simultaneous interval] | Median search time at n = 1,024, KCI / GCM |
| ---: | ---: | ---: | ---: | ---: |
| 0.4 | .05 | −.016 | −.010 [−.017, −.002] | 34.0 min / 81 s |
| 0.4 | .10 | −.029 | −.018 [−.027, −.009] | 39.6 min / 113 s |
| 1.6 | .05 | +.336 | +.212 [+.192, +.233] | 32.8 min / 57 s |
| 1.6 | .10 | +.297 | +.190 [+.170, +.209] | 35.9 min / 72 s |

At ω = 1.6 KCI led on all 48 graphs at both thresholds at the larger sample size. GCM recovered 284 of the 694 true edges it had lost at order one at α = .10. The [paired extension](results/frequency/size/README.md) measures sensitivity to sample size on these same graphs. It does not establish a rule for choosing a test on a new graph.

<details>
<summary>First-step screening and residual covariance on the original curved graphs</summary>

**How much depends on the first step of PC-Stable?** On 48 curved evaluation graphs, [using the same HSIC test for every marginal query](results/common-hsic/README.md) raised kernel ridge GCM's adjacency F1 from .563 to .609. KCI already used HSIC and scored .906. At α = .10, the upper boundary of the original grid, the difference was .297 [95% interval .275, .320]. GCM lost only 9 of 1,418 true edges at the first step with HSIC, then lost 694 when conditioning on one variable. KCI lost 9 and 59. Of GCM's 426 original first-step misses, [420 moved to the next step](results/common-hsic/README.md#which-edges-changed) and six still failed immediately. The main gain was fewer false edges (300 to 129).

**Why does the standalone comparison look different?** GCM targets residual covariance. In the graphs, a direct nonlinear edge can carry little of it. On new draws, [547 of GCM’s 694 stopping queries](results/residual-signal/README.md) had an estimated standardized signal below 2 in absolute value. The same held for 100 of 714 first queries on true edges that survived that step. These groups depend on the original search. [Selecting the GCM penalty](results/graph-penalty/README.md) on 24 training graphs changed evaluation F1 from .609 to .613.

</details>

**Comparisons with other tests at ω = 1.6.** On the original [paired 20-variable graphs](results/nonlinear-graphs/README.md), KCI led normal-score Fisher Z on curved equations (.906 versus .504 adjacency F1). With linear equations the order reversed (.750 versus .802). On the curved graphs the median search took 35.83 and 0.27 seconds, respectively. [GFCM at the same threshold](results/gfcm-graph/README.md) reached .728 in 17.17 seconds. Stopping after the initial HSIC tests gave .677.

**Collider decisions tell a different story.** On KCI's estimated skeletons, calling every candidate a collider already gave mean F1 of .337. The first separating set raised it to .377. On [369 triples where all six original methods got the local skeleton right](results/collider-baselines/README.md), KCI correctly classified 48.2%, kernel ridge GCM 54.7% and declaring no colliders 62.6%. Balanced accuracy was 58.4%, 63.0% and 50.0%, respectively. This intersection covered only 9.2% of the true unshielded triples. [Precision and recall under majority voting](results/collider-rules/README.md)

**What do the nine fitted networks establish?** The [continuous networks](results/networks/README.md) are all linear Gaussian. Their four candidates omit KCI and kernel ridge GCM, so these networks provide no external check on the nonlinear ordering above. All nine networks use simulated observations from fitted models.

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

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.11.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.11.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
