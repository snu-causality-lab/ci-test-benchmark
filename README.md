# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared continuous, categorical, and mixed datasets. The benchmark measures standalone Type I error, power, completion, time, and memory. Discovery results cover PC-Stable and FCI on designed graphs and PC-Stable on simulated draws from nine published fitted networks.

[Compare tests on the same data](docs/ci-tests/README.md#native-type-i-error-on-shared-data) · [Browse 38 configurations](docs/ci-tests/README.md#compare-configurations) · [Choose by data type](docs/methods.md#choose-a-ci-test) · [All results](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

**With many irrelevant covariates, a null rejection rate near 5% can conceal poor adjustment.** We changed the sign of one coefficient in a linear Gaussian model with 256 observations and 100 covariates. Both versions satisfy conditional independence. On the same 2,000 pairs of datasets, the effect depended on the test and its settings. The nominal level was 5%.

| CI test | Near cancellation | Reinforcement | Paired change in percentage points |
| --- | ---: | ---: | ---: |
| Fisher Z adjusting for all 100 covariates | 5.40% | 5.40% | 0.00 |
| Balanced KCI, doubled Z width and ridge 1 | 4.55% | 57.40% | +52.85 |
| OLS GCM | 13.10% | 13.10% | 0.00 |
| Kernel ridge GCM | 9.20% | 14.65% | +5.45 |
| RCoT | 20.40% | 48.55% | +28.15 |
| Empirical causal-learn KCI | 0.65% | 7.15% | +6.50 |
| Causal-learn KCI, median XY | 0.40% | 2.90% | +2.50 |

**Does this happen with few covariates?** With just two or three covariates, no change exceeded 0.80 percentage points in absolute value. For the balanced kernel the change reached +6.70 points with 20 and +27.35 with 50. The [paired comparison](results/sign-dimensions/README.md) adds irrelevant covariates to the same data. It does not explain errors in the graph searches below, which condition on at most three variables.

**How we chose the example.** Balanced KCI with doubled Z width [stood out after 12 rejections in 240 nulls](docs/kci-replication-plan.md). It showed the largest change among the [six of 40 settings](results/kci-screen/README.md) with earlier rates of 2.5–7.5%. On the separate paired samples above, those six rejected 3.30–4.95% under cancellation and 12.40–57.40% under reinforcement.

**What about conservative settings?** We also tested all 16 below that range. For [15 of the combined 22](results/kci-conservative/README.md), the upper endpoints of the pointwise 95% Wilson intervals were at most 7.5% under both signs. Twelve had at most 0.30% power in either design. Median XY had 25.10% and 61.55% power at innovation correlation +3/16. Its null rejection exceeded 20% in two earlier designs with 20 covariates.

**Can calibration recover power?** In one of the 12 settings, native power was 0.05% and 0.30%. Calibrating on separate null draws from each design gave 50.10% and 61.35%. When we [transferred the cancellation cutoffs](results/kci-rank-transfer/README.md) to reinforcement, 20 of 22 settings rejected at least 15% of nulls.

The GCM ordering depends on the OLS scale. A [degrees-of-freedom diagnostic](results/sign-extension/ols.md) moved the OLS rate to 5.30% in both designs.

[Paired intervals and power](results/sign-extension/README.md) · [All 22 KCI settings](results/kci-conservative/README.md) · [Binary data](results/binary-sign/README.md) · [Reproduction](docs/diagnostics-replay.md)

## Results at a glance

[![Selected typed-suite scenarios showing Type I error at nominal 5%, Type I error after calibration, and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The three columns per scenario show Type I error at nominal 5%, Type I error after calibration, and power after calibration. We estimate the calibrated cutoff on separate reference null simulations and apply it to the evaluation nulls and alternatives. [All seven scenarios and figure guide](docs/figures/README.md) · [Browse test configurations](results/typed-mixed/catalog/README.md)

**Power under opposite effects.** In a curved model with two covariates, four tests had observed native null rejection at or below 7.5%. Kernel ridge GCM had the highest observed power among them for both positive and negative correlations (84.6% and 79.6%, with 5.4% null rejection). With 20 covariates, all six tests exceeded 7.5% native null rejection. After separate null calibration there, kernel ridge GCM led empirical KCI by 29.58 points for positive correlation and trailed it by 10.00 points for negative correlation. [All six tests](results/direction/README.md) · [Paired differences](results/direction/pairs/README.md)

**Power grades depend on which comparisons qualify.** Removing the 2.5–7.5% requirement on observed Type I error after calibration changed **13 of 29** grades, including all four Weak grades. When we [matched the comparison counts](results/grade-counts/README.md) by sampling uniformly from the expanded set, the expected number of changes was 10.26. The guide shows both grading rules. [Why the grades change](results/size-selection/README.md) · [How much individual designs matter](results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

Two controlled comparisons show why the configuration matters. In a sign-switching design, changing only KCI's conditioning bandwidth raised calibrated power from 10.0% to 85.0%. On 500 fresh mixed-conditioning nulls, FFCI rejected all 500 at its default settings. Allowing category-specific slopes and reducing the ridge penalty together cut that count to 27. Each change alone still gave 500 rejections. A second design tested the role of the X feature regression on fresh samples. [KCI bandwidth comparison](results/sensitivity/README.md#which-kci-bandwidth-mattered) · [FFCI on GFCM CC](results/mixed-replay/gfcm-cc-ffci-factors/README.md) · [FFCI on sawtooth data](results/mixed-replay/sawtooth-known-x/README.md)

**Equal tuning budgets in datasets.** When KCI, RCoT and kernel ridge GCM each received [four settings and 320 development datasets](results/equal-tuning/README.md) per design, none of the four settings qualified in 11 of 24 comparisons. With the specified fallback, seven choices had native Type I error between 2.5% and 7.5% on separate evaluation draws.

### When two common causes cancel

The left and right entries use the same noise and conditioning variables. Each additional column of Z is independent of the endpoints. The [original 100-covariate study](results/kci-controls/README.md) also includes a control that ignores Z.

[![Native Type I error under cancellation and reinforcement for seven tests with 2, 3, 20, 50 and 100 conditioning variables](results/sign-dimensions/rates.svg)](results/sign-dimensions/README.md)

**How repeatable was tuning?** In a separate analysis of the earlier 40-setting grid, the rule repeated its original choice in 54.40% of resamples for the curved model with 100 covariates. No candidate qualified in 7.45%. Including the prescribed fallback, mean null rejection reached 15.49%. [How selection and evaluation varied](results/kci-controls/README.md#how-often-did-tuning-choose-the-same-setting)

[All rates, power and paired differences](results/kci-controls/README.md) · [40 KCI settings](results/kci-dimension/README.md) · [Earlier independent replication](results/kci-dimension/README.md#fresh-replication) · [Adding irrelevant covariates](results/challenge-v2/README.md) · [Replay the trials](results/kci-controls/README.md#reproduction)

## Find results for your data

[Add your own CI test](docs/add-a-test.md) · [Download trial records and reproduce the tables](docs/reproduction.md#replay-the-second-release) · [Prespecified evaluation plan](docs/evaluation-plan-v2.md)

For continuous endpoints and mixed covariates, see the [comparison at n = 1,000](results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning). For causal discovery, see [nine fitted networks](results/networks/README.md) and [PC-Stable and FCI recovery](results/README.md#causal-discovery).

| Inputs or priority | Where to look |
| --- | --- |
| Binary data and sparse strata | [Stratified G² with two null references, DG LRT and GFCM](results/binary-sign/README.md) |
| Many conditioning variables or weak dependence | [17 cases with up to 100 covariates, local alternatives and semi-synthetic data](results/challenge-v2/README.md) |
| Tuning under a time limit or running many queries | [Five tuning grids and throughput at 10,000 and 50,000 observations](results/budget-scale/README.md) |
| Continuous and approximately Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical | [Dense binary strata](results/extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) |
| Mixed or ordinal | [Choose by the types of X, Y, and the conditioning variables](docs/methods.md#mixed-data) · [Type I error and power](results/typed-mixed/accuracy/README.md) |
| Runtime, memory, or hyperparameters | [Single-CPU profiles](results/README.md#time-and-memory) · [Sensitivity to kernel width, feature count, and ridge](results/sensitivity/README.md) |

## Causal discovery and test selection

**How much depends on the first step of PC-Stable?** On 48 curved evaluation graphs, [using the same HSIC test for every marginal query](results/common-hsic/README.md) raised kernel ridge GCM's adjacency F1 from .563 to .609. KCI already used HSIC and scored .906. The remaining difference was .297 [95% interval .275, .320]. GCM lost only 9 of 1,418 true edges at the first step with HSIC, then lost 694 when conditioning on one variable. KCI lost 9 and 59. This comparison holds the first step fixed. Later steps can visit different queries.

On [paired 20-variable graphs](results/nonlinear-graphs/README.md), empirical KCI reached adjacency F1 of **0.906** versus **0.504** for normal-score Fisher Z under curved structural equations. With linear equations the order reversed (0.750 versus 0.802). Each test used a threshold chosen on separate training graphs. On curved data the median search took 35.83 seconds for KCI and 0.27 seconds for normal-score Fisher Z. KCI also had the highest mean collider F1 (**0.377**, compared with 0.128–0.296 for the other five). Of 2,456 declared unshielded colliders, 1,819 were false. Voting across separating sets raised KCI's collider precision from 25.9% to 33.6% but lowered recall from 65.5% to 49.7%. [Where the errors arose](results/collider-rules/README.md)

**Where did choosing a CI test by fixed-query accuracy go wrong?** Most of the loss relative to the type-specific defaults came from HEALTHCARE. The loss persisted there when we used separate labeled training data from the target network itself. Entries show mean adjacency F1 differences from the default, in points on a 0–100 scale. Each pair reverses the training and evaluation halves.

| Training data for fixed queries | All nine targets | HEALTHCARE alone | Other eight targets |
| --- | ---: | ---: | ---: |
| Two other networks of the same type | −1.10 / −0.96 | −8.54 / −10.73 | −0.17 / +0.26 |
| Target network | +0.15 / −0.33 | −9.10 / −11.90 | +1.31 / +1.11 |

The intervals with reselection exclude zero on HEALTHCARE and include zero across the other eight targets for both rules. On HEALTHCARE, [replacing the 16 queries with 198 oracle queries](results/networks/healthcare-bank/README.md) improved target-trained selection by 7.71 and 9.22 points. GFCM still led by 1.38 and 2.68 points on average. [One repeated block](results/networks/healthcare-bank/README.md#completion-and-the-repeated-gfcm-block) affected the size of the improvement in the reverse split. A separate development suite gave +0.25 [−0.12, +0.61] points across all nine targets. [Paired intervals and all omissions](results/networks/local/README.md) · [Rules, costs and defaults](results/networks/README.md#test-selection-for-pc-stable-on-held-out-networks)

| What you want to know | Results |
| --- | --- |
| How sensitive is HEALTHCARE selection to the queries? | [All 198 oracle queries](results/networks/healthcare-bank/README.md) · [Comparisons with 16 queries](results/networks/healthcare-bank/subsets/README.md) · [Change only one class](results/networks/healthcare-bank/classes/README.md) |
| Does the test choice change with nonlinear structural equations or α? | [Six CI tests on 72 paired DAGs](results/nonlinear-graphs/README.md) |
| Does the best test for finding edges also recover colliders? | [PC-Stable on 20, 50 and 100 variables](results/large-graphs/README.md) |
| How do tests perform on published networks? | [Nine fitted networks and 2,160 simulated datasets](results/networks/README.md) · [Per-test error, power, time, and memory](results/networks/methods.csv) |
| Does calibration change the comparison? | [How ties affect mixed-data coverage](results/networks/rank-calibration/README.md) · [PC-Stable on MEHRA with test-specific cutoffs](results/networks/mehra-cutoffs/README.md) |
| Does a test choice work on a different network? | [Shared recorded training-time limit](results/networks/budget-replay/README.md) · [Matched fixed queries on MEHRA](results/networks/matched-bank/README.md) · [Transfer across designed simulations](results/transfer/README.md) |
| How do the tests affect PC-Stable and FCI? | [Graph recovery across five sample sizes](results/discovery/README.md) · [Other PC-Stable and FCI studies](results/README.md#causal-discovery) |

[Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Implementation checks](docs/implementation.md) · [Reproduction guide](docs/reproduction.md) · [Literature](docs/literature.md)

The SNU Causality Lab led this project and used an AI-driven workflow for development, experiments, and implementation checks.

## Citation

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.7.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.7.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
