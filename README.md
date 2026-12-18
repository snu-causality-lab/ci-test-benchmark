# Conditional independence test benchmark

This benchmark gives eligible conditional independence tests the same synthetic datasets and compares them inside fixed causal discovery algorithms. It measures Type I error, power, computation time, worker memory, and failures across continuous, categorical, and mixed data.

The benchmark registers **32 test configurations**. The [case-by-method matrix](results/gfcm-ffci/catalog/case-method-matrix.csv) shows which configurations run in each scenario. The [journal methods table](docs/journal-methods.md) covers 32 papers and links their designs and software.

[Python quickstart](docs/reproduction.md#quickstart) · [Browse results](results/README.md)

## Results at a glance

[![Heatmap of nominal and attained Type I error and calibrated power for 18 CI test configurations across five scenarios](docs/figures/extension-overview.png)](docs/figures/extension-overview.png)

The six-method extension shows 18 configurations across five scenarios, including six procedures added for that run. The first panel estimates Type I error at nominal 5% using each test's own p-values. The other panels use cutoffs fitted on simulated null data. A separate null sample estimates the attained Type I error for each test. Compare calibrated power alongside that rate. Cite the corrected tables for both categorical cases. [Corrected categorical tables](results/extension-categorical/accuracy/README.md) · [Figure inputs and rendering](docs/figures/README.md) · [Original holdout heatmaps](results/holdout-frozen/holdout.pdf)

- In the sparse categorical case, the χ² reference for G² rejected 159 of 160 null datasets at nominal 5%. Within-stratum permutation G² rejected 9. After calibration, their Type I error rates were 8.8% and 6.2%, with power of 38.8% and 36.2%. The paired 95% bootstrap interval for the power difference ran from −8.8 to 22.5 percentage points. [Categorical results](results/extension-categorical/README.md) · [Paired intervals](results/extension-categorical/accuracy/paired-bootstrap.csv)
- After independent null calibration, CIml rejected 52 of 80 graded alternatives and 4 of 80 symmetric alternatives in the mixed case, with 12 of 160 null rejections. [Accuracy results](results/extension-accuracy/README.md)
- Across five null datasets with 1,536 observations and five conditioning variables, cold median wall time was 5.41 seconds for empirical-bandwidth KCI and 10.03 seconds for causal-learn FastKCI 0.1.4.8. Median peak worker memory was 317 MiB and 156 MiB, respectively, on one logical CPU of an Intel Xeon Gold 6342. [Cost results](results/extension-cost/README.md) · [Backend settings](docs/implementation.md#what-the-packages-run)

[Experimental protocol](docs/protocol.md) · [Experiment independence checks](docs/experiment-checks.md) · [Implementation checks](docs/implementation.md)

## Run or inspect the benchmark

The reproduction guide covers the pinned Python, R, and compiled backends. [Reproduction guide](docs/reproduction.md)

| Workload | Manifest and scope | Results |
| --- | --- | --- |
| Original holdout | [Five scenarios and 69,440 completed calls](suites/holdout-frozen.json) | [Accuracy results and verification](results/holdout-frozen/README.md) |
| Six-method accuracy extension | [Five scenarios and 11,700 completed calls](suites/extension-frozen.json) | [Original run](results/extension-accuracy/README.md) · [Corrected categorical results](results/extension-categorical/accuracy/README.md) |
| GFCM and Tetrad FFCI | [Accuracy and cold cost with fresh seeds](suites/gfcm-ffci-accuracy.json) | [Standalone accuracy, resource use, and PC-Stable](results/gfcm-ffci/README.md) |
| Cold resource profile | [286 completed calls](suites/extension-cost.json) | [Timing and memory](results/extension-cost/README.md) · [Corrected categorical timings](results/extension-categorical/cost/README.md) |
| Causal discovery | [Fixed queries and adaptive search on small graphs](results/verification/graph-configs.json) | [Binary PC-Stable](results/graph-binary/README.md) · [Mixed PC-Stable](results/graph-mixed/README.md) · [Latent FCI](results/fci-identity/README.md) |

The standalone experiments use i.i.d. observations and scalar endpoints. Read rejection rates within each data-generating mechanism and compare timing within the same execution mode and platform.
