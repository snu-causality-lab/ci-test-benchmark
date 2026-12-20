# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared synthetic datasets. Find tests for your data and compare Type I error, power, runtime, memory, and failures.

[Choose a CI test](docs/methods.md#choose-a-ci-test) · [PC-Stable and FCI results](results/README.md#causal-discovery) · [Run the benchmark](docs/reproduction.md#quickstart)

## Find results for your data

| What you need | Where to start |
| --- | --- |
| Continuous Gaussian | [Gaussian control and Fisher Z](results/typed-mixed/accuracy/README.md#continuous-gaussian) |
| Nonlinear or tail dependence | [Sign-changing association](results/extension-accuracy/accuracy/README.md#continuous-sign-changing-association) · [Tail dependence](results/extension-accuracy/accuracy/README.md#continuous-tail-dependence) |
| Categorical with sparse strata | [Sparse binary strata](results/extension-categorical/accuracy/README.md#sparse-binary-strata) · [Dense comparison](results/extension-categorical/accuracy/README.md#dense-binary-strata) |
| Mixed or ordinal inputs | [Choose by X, Y, and Z](docs/methods.md#mixed-data) |
| Time or memory limit | [Single-CPU resource profiles](results/README.md#time-and-memory) |

## Results at a glance

[![Selected typed-suite scenarios. For each test, adjacent cells show Type I error at nominal 5%, Type I error after calibration, and power after calibration.](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

The heatmap shows four of the seven typed scenarios. Compare power with Type I error measured at the same cutoff on independent evaluation nulls. [Full heatmap and figure guide](docs/figures/README.md) · [38 configurations across benchmark suites](results/typed-mixed/catalog/README.md)

[All results](results/README.md) · [Data generators](docs/data.md) · [Experimental protocol](docs/protocol.md) · [Reproduction and installed backends](docs/reproduction.md) · [Literature](docs/literature.md)
