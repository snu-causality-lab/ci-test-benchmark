# Conditional independence test benchmark

Compare conditional independence (CI) tests on shared datasets with known ground truth. Standalone experiments report Type I error, power, time, peak worker memory, and failures. PC-Stable and FCI experiments report graph recovery and query counts.

[Python quickstart](docs/reproduction.md#quickstart) · [Results](results/README.md) · [38 test configurations](results/typed-mixed/catalog/README.md) · [Data generators](docs/data.md) · [Literature](docs/literature.md)

## Results at a glance

[![Heatmap of nominal and attained Type I error and calibrated power, grouped by data type and test construction](docs/figures/typed-mixed.png)](docs/figures/typed-mixed.png)

The heatmap covers 14 configurations in the typed suite. It shows Type I error at nominal 5%, then Type I error and power after calibration on independent simulated nulls. Read power alongside the corresponding Type I error. [Typed results](results/typed-mixed/README.md) · [Figure guide](docs/figures/README.md)

| Data | Result |
| --- | --- |
| Continuous | When conditional correlation changes sign across Z, Fisher Z and causal-learn’s RBF KCI rejected 7/80 and 63/80 alternatives after null calibration. They rejected 5/160 and 7/160 evaluation nulls, respectively. [Continuous results](results/extension-accuracy/README.md) |
| Categorical | In sparse binary strata, asymptotic G² rejected 159/160 nulls at nominal 5%. Within-stratum permutation G² rejected 9/160. [Categorical results](results/extension-categorical/README.md) |
| Mixed | In GFCM's spread design with mixed conditioning, all FFCI p-values tied at zero. Ranking the raw statistic against simulated nulls yielded 6% Type I error and 100% power. [FFCI rank comparison](results/mixed-replay/gfcm-cc-ffci-rank/README.md) |

The [mixed-data results](results/mixed-replay/README.md) also include the Popescu Confounder design and a sawtooth experiment that varies the nominal shift and quadratic term independently. In sawtooth, conditional randomization uses the known law of X given Z to calibrate the same FFCI and MRCIT statistics.

## Run or inspect the benchmark

- [Reproduction guide](docs/reproduction.md) covers the Python quickstart, pinned R and compiled backends, and frozen experiments.
- [Method guide](docs/methods.md) explains which configurations apply to each data type and how their statistics, assumptions, and settings differ.
- [Experimental protocol](docs/protocol.md), [population and split checks](docs/experiment-checks.md), and [backend checks](docs/implementation.md) document how the comparisons were verified.
