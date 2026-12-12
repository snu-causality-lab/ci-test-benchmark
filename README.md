# Conditional independence test benchmark

This benchmark compares conditional independence tests on paired synthetic datasets and inside causal discovery algorithms. It measures Type I error, power, computation time, worker memory, and failures across continuous, categorical, and mixed data.

The code registers **30 configurations** across kernel, residual, randomization, prediction, and likelihood-ratio procedures. The [case-by-method matrix](results/catalog/case-method-matrix.csv) shows where they run. The [journal methods table](docs/journal-methods.md) covers 32 papers and links their designs and software.

## Results at a glance

[![Heatmap of nominal and attained Type I error and calibrated power for 18 CI test configurations across five scenarios](docs/figures/extension-overview.png)](docs/figures/extension-overview.png)

At a 5% target, the heatmap shows Type I error with the test's own p-values, then Type I error and power after calibration against an independent set of simulated null datasets. The categorical cases come from the corrected replay. [Figure inputs and rendering](docs/figures/README.md) · [Original holdout heatmaps](results/holdout-frozen/holdout.pdf)

- In the sparse categorical case, the χ² reference for G² rejected 159 of 160 null datasets at nominal 5%. Within-stratum permutation G² rejected 9. [Categorical results](results/extension-categorical/README.md)
- After independent null calibration, CIml rejected 52 of 80 graded alternatives and 4 of 80 symmetric alternatives in the mixed case, with 12 of 160 null rejections. [Accuracy results](results/extension-accuracy/README.md)
- Across five null datasets with 1,536 observations and five conditioning variables, cold median wall time was 5.41 seconds for empirical-bandwidth KCI and 10.03 seconds for causal-learn FastKCI 0.1.4.8. Median peak worker memory was 317 MiB and 156 MiB, respectively, on one logical CPU of an Intel Xeon Gold 6342. [Cost results](results/extension-cost/README.md) · [Backend settings](docs/implementation.md#what-the-packages-run)

[Experimental protocol](docs/protocol.md) · [Experiment independence checks](docs/experiment-checks.md) · [Implementation checks](docs/implementation.md)

## Run or inspect the benchmark

Start with the [Python quickstart](docs/reproduction.md#quickstart) or [browse the results](results/README.md). The reproduction guide covers R and compiled backends, including BLITZ, FastKCI, CIml, conditional distance covariance, wUCI, and the mixed conditional Gaussian LRT.

| Workload | Fixed design | Results |
| --- | --- | --- |
| Original holdout | [Five scenarios and 69,440 completed calls](suites/holdout-frozen.json) | [Accuracy results and verification](results/holdout-frozen/README.md) |
| Six-method accuracy extension | [Five scenarios and 11,700 completed calls](suites/extension-frozen.json) | [Full run](results/extension-accuracy/README.md) · [Corrected categorical replay](results/extension-categorical/README.md) |
| Cold resource profile | [286 completed calls](suites/extension-cost.json) | [Timing and memory](results/extension-cost/README.md) · [Corrected categorical timings](results/extension-categorical/cost/README.md) |
| Causal discovery | [Fixed queries and adaptive search on small graphs](results/verification/graph-configs.json) | [Binary PC-Stable](results/graph-binary/README.md) · [Mixed PC-Stable](results/graph-mixed/README.md) · [Latent FCI](results/fci-identity/README.md) |

The standalone experiments use i.i.d. observations and scalar endpoints. Read rejection rates within each data-generating mechanism and compare timing within the same execution mode and platform.
