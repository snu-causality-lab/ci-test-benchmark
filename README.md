# Conditional independence test benchmark

Compare conditional independence tests on shared datasets. Standalone workloads measure Type I error, power, computation time, worker memory, and failures. Separate PC-Stable and FCI runs report graph recovery and query counts. [Discovery results](results/README.md#causal-discovery)

[Python quickstart](docs/reproduction.md#quickstart) · [Browse results](results/README.md) · [38 configurations](results/typed-mixed/catalog/README.md) · [Data generators and provenance](docs/data.md) · [Published tests and designs](docs/literature.md)

## Results at a glance

[![Heatmap of nominal and attained Type I error and calibrated power, grouped by data type and test construction](docs/figures/typed-mixed.png)](docs/figures/typed-mixed.png)

The figure shows nominal Type I error at 5%, then Type I error and power after calibration on independent null simulations. Read calibrated power alongside the attained Type I error. The typed suite compares 14 configurations across continuous, categorical, and mixed scenarios. Each case uses 100 reference nulls, 160 evaluation nulls, and 80 alternatives. [Accuracy, timings, and failure counts](results/typed-mixed/README.md) · [Earlier extension heatmap](docs/figures/extension-overview.png)

| Data | Threshold | Example |
| --- | --- | --- |
| **Continuous** | Null calibrated | Fisher Z and Gaussian RBF KCI rejected 7/80 and 63/80 alternatives where conditional correlation reverses sign across Z. They rejected 5/160 and 7/160 evaluation nulls, respectively. [Accuracy](results/extension-accuracy/README.md) · [Time and memory](results/extension-cost/README.md) |
| **Categorical** | Nominal 5% | In sparse binary strata, asymptotic G² rejected 159/160 nulls and within-stratum permutation G² rejected 9/160. [Corrected accuracy and timings](results/extension-categorical/README.md) |
| **Mixed** | Nominal 5% | With continuous X and a three-level response whose probabilities depend on residual magnitude, MXM MM and MRCIT rejected 0/80 and 26/80 alternatives. They rejected 6/160 and 7/160 nulls, respectively. [Accuracy and failure details](results/typed-mixed/README.md) |

Compare methods within a data scenario. Parametric tests include Gaussian partial correlation, conditional and degenerate Gaussian likelihood ratios, and fixed-basis regression likelihood ratios. A prespecified nonlinear basis or logistic link can be parametric. Kernel and nearest-neighbor tests use different statistical assumptions and calibration procedures. Residual-moment and conditional randomization tests have their own targets and inputs. [Method assumptions and settings](docs/methods.md)

The synthetic scenarios include benchmark designs, replays of published equations from Strobl et al. and Runge, and the released GFCM and Popescu mixed-data generators. The sawtooth follow-up varies the nominal shift and the continuous quadratic term independently. [Source and generator for each workload](docs/data.md) · [Mixed generator replay](results/mixed-replay/README.md)

[Experimental protocol](docs/protocol.md) · [Experiment independence checks](docs/experiment-checks.md) · [Implementation checks](docs/implementation.md)

## Run or inspect the benchmark

The reproduction guide covers the pinned Python, R, and compiled backends. [Reproduction guide](docs/reproduction.md)

| Workload | Manifest and scope | Results |
| --- | --- | --- |
| Original holdout | [Five scenarios and 69,440 completed calls](suites/holdout-frozen.json) | [Accuracy results and verification](results/holdout-frozen/README.md) |
| Six-method accuracy extension | [Five scenarios and 11,700 completed calls](suites/extension-frozen.json) | [Original run](results/extension-accuracy/README.md) · [Corrected categorical results](results/extension-categorical/accuracy/README.md) |
| GFCM and Tetrad FFCI | [Accuracy and cold cost with fresh seeds](suites/gfcm-ffci-accuracy.json) | [Standalone accuracy, resource use, and PC-Stable](results/gfcm-ffci/README.md) |
| Typed mixed-data comparison | [Nominal and ordinal endpoints and mixed conditioning](suites/typed-mixed-accuracy.json) | [Accuracy, computation, and failure details](results/typed-mixed/README.md) |
| Mixed generator replay | [GFCM, Popescu, and a paired sawtooth comparison](suites/mixed-replay.json) | [Type I error, power, and same-statistic oracle CRT](results/mixed-replay/README.md) |
| Cold resource profile | [286 completed calls](suites/extension-cost.json) | [Timing and memory](results/extension-cost/README.md) · [Corrected categorical timings](results/extension-categorical/cost/README.md) |
| Causal discovery | [Fixed queries and adaptive search on small graphs](results/verification/graph-configs.json) | [Binary PC-Stable](results/graph-binary/README.md) · [Mixed PC-Stable](results/graph-mixed/README.md) · [Latent FCI](results/fci-identity/README.md) |

The standalone experiments use i.i.d. observations and scalar endpoints. Read rejection rates within each data-generating mechanism and compare timing within the same execution mode and platform.
