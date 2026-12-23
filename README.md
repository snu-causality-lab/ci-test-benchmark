# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared synthetic datasets for continuous, categorical, and mixed inputs. The results cover standalone Type I error, power, runtime, memory, and completion, as well as graph recovery in PC-Stable and FCI.

The SNU Causality Lab led this project and used an AI-driven workflow to develop the benchmark, run experiments, and check implementations. [Implementation checks](docs/implementation.md) · [Reproduction guide](docs/reproduction.md)

[Choose a CI test](docs/methods.md#choose-a-ci-test) · [PC-Stable and FCI results](results/README.md#causal-discovery) · [Run a quickstart](docs/reproduction.md#quickstart)

## Find results for your data

| What you need | Where to start |
| --- | --- |
| Continuous Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical inputs | [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) · [Dense binary strata](results/extension-categorical/accuracy/README.md#dense-binary-strata) |
| Mixed or ordinal inputs | [Choose by X, Y, and Z](docs/methods.md#mixed-data) · [Mixed and ordinal results](results/typed-mixed/accuracy/README.md) |
| Sensitivity to hyperparameters | [KCI bandwidths, RCIT and RCoT features, and GCM-KRR penalties](results/sensitivity/README.md) · [Heatmap](results/sensitivity/primary.png) |
| Choosing a test for a different population | [How well do test choices transfer?](results/transfer/README.md) · [50 target comparisons](results/transfer/transfer.png) |
| External benchmark networks | [Nine fitted networks across three data types](results/networks/README.md) · [Selection results](results/networks/selection.png) |
| Causal discovery | [Does standalone accuracy predict graph recovery?](results/discovery/README.md) · [Why PC-Stable missed a mixed-data collider](results/discovery/README.md#why-did-pc-stable-miss-the-collider) |
| Time or memory limit | [Single-CPU resource profiles](results/README.md#time-and-memory) |

## Results at a glance

[![Selected typed-suite scenarios. For each test, adjacent cells show Type I error at nominal 5%, Type I error after calibration, and power after calibration.](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The heatmap shows four of the seven typed scenarios. Calibration uses separate reference nulls for each configuration and scenario. The resulting cutoff is applied to both evaluation nulls and alternatives. [Full heatmap and figure guide](docs/figures/README.md) · [38 configurations, including variants of the same test](results/typed-mixed/catalog/README.md)

### Does a good choice carry over to another population?

We chose a CI test on one simulated population and evaluated it in PC-Stable or FCI on another. Ranking tests by fixed-query balanced accuracy improved mean adjacency F1 by **0.99 points** on a 0–100 scale over uniform choice. Ranking them by pilot graph recovery improved it by **1.09 points**. Both rules lost to uniform choice in some settings, and their order changed when we swapped the sample halves. [Selection errors, costs and uncertainty](results/transfer/README.md)

[![Differences in graph recovery for tests selected on another population, by target scenario and sample size](results/transfer/transfer.png)](results/transfer/README.md)

On nine external fitted networks, pilot search improved mean adjacency F1 by 2.44 points over fixed-query selection when both learned from other networks of the same data type. It used 10.5 times the summed training worker time. Choices fixed on the development simulations differed by 0.06 points. [External network results and heatmap](results/networks/README.md)

[All results](results/README.md) · [Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Reproduction and installed backends](docs/reproduction.md) · [Literature](docs/literature.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
