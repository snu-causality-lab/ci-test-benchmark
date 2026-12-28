# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared continuous, categorical, and mixed datasets. The benchmark measures standalone Type I error, power, completion, time, and memory. Discovery results cover PC-Stable and FCI on designed graphs and PC-Stable on simulated draws from nine published fitted networks.

[Compare 38 test configurations](docs/ci-tests/README.md) · [Choose by data type](docs/methods.md#choose-a-ci-test) · [Results on nine external networks](results/networks/README.md) · [All results](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

The [method pages](docs/ci-tests/README.md#compare-configurations) show when to try each test, its assumptions, observed strengths and limitations, and the settings that matter. **Read the repeat percentage beside each grade.** Only [7 of 29 overall power grades](results/rating-stability/README.md) drew on at least two designs and repeated in at least 80% of paired bootstrap samples.

[Add your own CI test](docs/add-a-test.md) · [Download trial records and reproduce the tables](docs/reproduction.md#replay-the-second-release) · [Prespecified evaluation plan](docs/evaluation-plan-v2.md)

For a standalone test with continuous endpoints and mixed covariates, start with the [mixed-conditioning comparison at n = 1,000](results/typed-mixed/accuracy/README.md#continuous-endpoints-with-mixed-conditioning). Check Type I error and completion before comparing power and cost. For graph discovery, start with [PC-Stable and FCI recovery](results/README.md#causal-discovery).

## Results at a glance

[![Selected typed-suite scenarios showing Type I error at nominal 5%, Type I error after calibration, and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The three columns per scenario show Type I error at nominal 5%, Type I error after calibration, and power after calibration. We estimate the calibrated cutoff on separate reference null simulations and apply it to the evaluation nulls and alternatives. [All seven scenarios and figure guide](docs/figures/README.md) · [Browse test configurations](results/typed-mixed/catalog/README.md)

Two controlled comparisons show why the configuration matters. In a sign-switching design, changing only KCI's conditioning bandwidth raised calibrated power from 10.0% to 85.0%. On 500 fresh mixed-conditioning nulls, FFCI rejected all 500 at its default settings. Allowing category-specific slopes and reducing the ridge penalty together cut that count to 27. Each change alone still gave 500 rejections. A second design tested the role of the X feature regression on fresh samples. [KCI bandwidth comparison](results/sensitivity/README.md#which-kci-bandwidth-mattered) · [FFCI on GFCM CC](results/mixed-replay/gfcm-cc-ffci-factors/README.md) · [FFCI on sawtooth data](results/mixed-replay/sawtooth-known-x/README.md)

### When conditioning on many variables

[![Native rejection at nominal 5% as irrelevant conditioning variables enter, for linear and nonlinear conditional means](results/challenge-v2/size.svg)](results/challenge-v2/README.md)

The plotted KCI configuration rejected every null at 100 conditioning variables. **Other settings gave very different results.** After [comparing 40 configurations](results/kci-dimension/README.md), we ran five of them on fresh samples. The table shows native Type I error at nominal 5%, with 2,000 null draws per column and 256 observations per draw.

| KCI setting | Linear Gaussian | Curved means |
| --- | ---: | ---: |
| Original dense median RBF, ridge 0.001 | 100% | 100% |
| Balanced joint input, doubled Z bandwidth, ridge 1 | **4.50%** | 19.35% |
| Causal-learn with median joint and Y widths, empirical Z width | 0.40% | **5.40%** |

[All five settings, power and intervals](results/kci-dimension/README.md#fresh-replication) · [Width, penalty and null heatmap](results/kci-dimension/size.svg) · [Download KCI trials](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.1.0)

## Find results for your data

| Inputs or priority | Where to look |
| --- | --- |
| Many conditioning variables or weak dependence | [17 cases with up to 100 covariates, local alternatives and semi-synthetic data](results/challenge-v2/README.md) |
| Tuning under a time limit or running many queries | [Five tuning grids and throughput at 10,000 and 50,000 observations](results/budget-scale/README.md) |
| Continuous and approximately Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Continuous with nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical | [Dense binary strata](results/extension-categorical/accuracy/README.md#dense-binary-strata) · [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) |
| Mixed or ordinal | [Choose by the types of X, Y, and the conditioning variables](docs/methods.md#mixed-data) · [Type I error and power](results/typed-mixed/accuracy/README.md) |
| Runtime, memory, or hyperparameters | [Single-CPU profiles](results/README.md#time-and-memory) · [Sensitivity to kernel width, feature count, and ridge](results/sensitivity/README.md) |

## Causal discovery and test selection

| What you want to know | Results |
| --- | --- |
| Does the best test for finding edges also recover colliders? | [PC-Stable on 20, 50 and 100 variables](results/large-graphs/README.md) |
| How do tests perform on published networks? | [Nine fitted networks and 2,160 simulated datasets](results/networks/README.md) · [Per-test error, power, time, and memory](results/networks/methods.csv) |
| Does calibration change the comparison? | [How ties affect mixed-data coverage](results/networks/rank-calibration/README.md) · [PC-Stable on MEHRA with test-specific cutoffs](results/networks/mehra-cutoffs/README.md) |
| Does a test choice work on a different network? | [Shared recorded training-time limit](results/networks/budget-replay/README.md) · [Matched fixed queries on MEHRA](results/networks/matched-bank/README.md) · [Transfer across designed simulations](results/transfer/README.md) |
| How do the tests affect PC-Stable and FCI? | [Graph recovery across five sample sizes](results/discovery/README.md) · [Other PC-Stable and FCI studies](results/README.md#causal-discovery) |

[Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Implementation checks](docs/implementation.md) · [Reproduction guide](docs/reproduction.md) · [Literature](docs/literature.md)

The SNU Causality Lab led this project and used an AI-driven workflow for development, experiments, and implementation checks.

## Citation

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.1.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.1.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
