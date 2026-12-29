# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared continuous, categorical, and mixed datasets. The benchmark measures standalone Type I error, power, completion, time, and memory. Discovery results cover PC-Stable and FCI on designed graphs and PC-Stable on simulated draws from nine published fitted networks.

[Compare tests on the same data](docs/ci-tests/README.md#native-type-i-error-on-shared-data) · [Browse 38 configurations](docs/ci-tests/README.md#compare-configurations) · [Choose by data type](docs/methods.md#choose-a-ci-test) · [All results](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

**A null rejection rate near 5% can conceal poor adjustment.** Six of 40 KCI settings met a 2.5–7.5% criterion when two common causes nearly cancelled. On 2,000 separate pairs of linear Gaussian datasets, [all six](results/kci-screen/README.md) stayed in that range under cancellation. **None did when the causes reinforced each other.** Changing one coefficient preserved conditional independence. The table compares selected configurations on the same pairs at a nominal 5%.

| CI test | Near cancellation | Reinforcement | Paired change in percentage points |
| --- | ---: | ---: | ---: |
| Fisher Z adjusting for all 100 covariates | 5.40% | 5.40% | 0.00 |
| Balanced KCI, doubled Z width and ridge 1 | 4.55% | 57.40% | +52.85 |
| OLS GCM | 13.10% | 13.10% | 0.00 |
| Kernel ridge GCM | 9.20% | 14.65% | +5.45 |
| RCoT | 20.40% | 48.55% | +28.15 |
| Empirical causal-learn KCI | 0.65% | 7.15% | +6.50 |

We highlighted the largest KCI change. That setting first drew attention [after we observed exactly 12 rejections in 240 nulls](docs/kci-replication-plan.md). The six qualifying settings combine three kernel choices with two null approximations. Their rates ranged from 3.30–4.95% under cancellation and 12.40–57.40% under reinforcement. The empirical-width causal-learn configuration fell below the original criterion.

The two GCM rows use different residual fits. The ordering depends on the OLS scale. A [diagnostic degrees-of-freedom adjustment](results/sign-extension/ols.md) moved the OLS rate to 5.30% in both designs.

[Paired intervals and power](results/sign-extension/README.md) · [All six KCI settings](results/kci-screen/README.md) · [Binary data](results/binary-sign/README.md) · [Reproduction](docs/selection-replay.md)

**Would you choose the same test for the opposite effect?** With two covariates in a curved model, reversing the innovation correlation from +3/16 to −3/16 changed Fisher Z's rejections after calibration from **148 to 0** out of 240. Empirical KCI went from **93 to 97**. Their native null rejection rates were 44.2% and 5.8%, respectively. Calibration used a separate sample from the exact null and yielded 2.5% and 2.1% on held-out nulls. [All six tests and paired intervals](results/direction/README.md)

**Power grades depend on which comparisons qualify.** Removing the 2.5–7.5% requirement on observed Type I error after calibration changed **13 of 29** grades, including all four Weak grades. The guide shows both results. [Why the grades change](results/size-selection/README.md) · [How much individual designs matter](results/rating-stability/README.md#what-changes-when-one-design-is-omitted)

[Add your own CI test](docs/add-a-test.md) · [Download trial records and reproduce the tables](docs/reproduction.md#replay-the-second-release) · [Prespecified evaluation plan](docs/evaluation-plan-v2.md)

For continuous endpoints and mixed covariates, see the [comparison at n = 1,000](results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning). For causal discovery, see [nine fitted networks](results/networks/README.md) and [PC-Stable and FCI recovery](results/README.md#causal-discovery).

## Results at a glance

[![Selected typed-suite scenarios showing Type I error at nominal 5%, Type I error after calibration, and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The three columns per scenario show Type I error at nominal 5%, Type I error after calibration, and power after calibration. We estimate the calibrated cutoff on separate reference null simulations and apply it to the evaluation nulls and alternatives. [All seven scenarios and figure guide](docs/figures/README.md) · [Browse test configurations](results/typed-mixed/catalog/README.md)

Two controlled comparisons show why the configuration matters. In a sign-switching design, changing only KCI's conditioning bandwidth raised calibrated power from 10.0% to 85.0%. On 500 fresh mixed-conditioning nulls, FFCI rejected all 500 at its default settings. Allowing category-specific slopes and reducing the ridge penalty together cut that count to 27. Each change alone still gave 500 rejections. A second design tested the role of the X feature regression on fresh samples. [KCI bandwidth comparison](results/sensitivity/README.md#which-kci-bandwidth-mattered) · [FFCI on GFCM CC](results/mixed-replay/gfcm-cc-ffci-factors/README.md) · [FFCI on sawtooth data](results/mixed-replay/sawtooth-known-x/README.md)

### When two common causes cancel

With 256 observations and 100 covariates, [the original paired comparisons](results/kci-controls/README.md) include five KCI configurations and three Fisher Z controls. The unadjusted Fisher Z row shows what happens when we ignore Z.

[![CI-null rejection for five KCI settings and three Fisher Z controls in two paired linear designs and a separate curved model](results/kci-controls/controls.svg)](results/kci-controls/README.md)

**How repeatable was tuning?** In a separate analysis of the earlier 40-setting grid, the rule repeated its original choice in 54.40% of resamples for the curved model with 100 covariates. No candidate qualified in 7.45%. Including the prescribed fallback, mean null rejection reached 15.49%. [How selection and evaluation varied](results/kci-controls/README.md#how-often-did-tuning-choose-the-same-setting)

[All rates, power and paired differences](results/kci-controls/README.md) · [40 KCI settings](results/kci-dimension/README.md) · [Earlier independent replication](results/kci-dimension/README.md#fresh-replication) · [Adding irrelevant covariates](results/challenge-v2/README.md) · [Replay the trials](results/kci-controls/README.md#reproduction)

## Find results for your data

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

On [paired 20-variable graphs](results/nonlinear-graphs/README.md), empirical KCI reached adjacency F1 of **0.906** versus **0.504** for normal-score Fisher Z under curved structural equations. With linear equations the order reversed (0.750 versus 0.802). Each test used a threshold chosen on separate training graphs. On curved data the median search took 35.83 seconds for KCI and 0.27 seconds for normal-score Fisher Z. KCI's collider F1 was only **0.377**. Of 2,456 declared unshielded colliders, 1,819 were false. Voting across separating sets raised KCI's collider precision from 25.9% to 33.6% but lowered recall from 65.5% to 49.7%. [Where the errors arose](results/collider-rules/README.md)

**Can fixed CI queries guide test selection for PC-Stable?** The source of the training data mattered. The table shows mean adjacency F1 relative to the data-type default, in points on a 0–100 scale. Selection used balanced accuracy on labeled fixed queries. The columns reverse the training and evaluation halves.

| Training source and evaluation targets | Even draws train | Odd draws train |
| --- | ---: | ---: |
| Two other networks of the same type, all nine targets | −1.10 | −0.96 |
| Same choices, omitting HEALTHCARE as a target | −0.17 | +0.26 |
| Target network simulations, all nine targets | +0.15 | −0.33 |

The transferred choices lost most of their ground on HEALTHCARE. Training on the target requires labeled simulations, and its advantage over transfer was uncertain after repeating selection. Training on a separate development suite gave +0.25 [−0.12, +0.61] points. [Paired intervals and all omissions](results/networks/local/README.md) · [Rules, costs and defaults](results/networks/README.md#test-selection-for-pc-stable-on-held-out-networks)

| What you want to know | Results |
| --- | --- |
| Does the test choice change with nonlinear structural equations or α? | [Six CI tests on 72 paired DAGs](results/nonlinear-graphs/README.md) |
| Does the best test for finding edges also recover colliders? | [PC-Stable on 20, 50 and 100 variables](results/large-graphs/README.md) |
| How do tests perform on published networks? | [Nine fitted networks and 2,160 simulated datasets](results/networks/README.md) · [Per-test error, power, time, and memory](results/networks/methods.csv) |
| Does calibration change the comparison? | [How ties affect mixed-data coverage](results/networks/rank-calibration/README.md) · [PC-Stable on MEHRA with test-specific cutoffs](results/networks/mehra-cutoffs/README.md) |
| Does a test choice work on a different network? | [Shared recorded training-time limit](results/networks/budget-replay/README.md) · [Matched fixed queries on MEHRA](results/networks/matched-bank/README.md) · [Transfer across designed simulations](results/transfer/README.md) |
| How do the tests affect PC-Stable and FCI? | [Graph recovery across five sample sizes](results/discovery/README.md) · [Other PC-Stable and FCI studies](results/README.md#causal-discovery) |

[Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Implementation checks](docs/implementation.md) · [Reproduction guide](docs/reproduction.md) · [Literature](docs/literature.md)

The SNU Causality Lab led this project and used an AI-driven workflow for development, experiments, and implementation checks.

## Citation

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.2.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.2.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
