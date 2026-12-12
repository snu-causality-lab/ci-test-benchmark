# Conditional independence test benchmark

This benchmark compares conditional independence tests on paired synthetic datasets and inside causal discovery algorithms. It measures type I error, power, computation time, worker memory, and failures across continuous, categorical, and mixed data.

The code registers **30 configurations** across kernel, residual, randomization, prediction, and likelihood-ratio procedures. The original holdout uses generators separate from development and contains **69,440 completed calls** with 16 configurations across five scenarios. Separate workloads compare backends inside PC-Stable and FCI. Use the [case-by-method matrix](results/catalog/case-method-matrix.csv) to see where each configuration runs and the [journal methods table](docs/journal-methods.md) for 32 papers, their assumptions, simulation designs, and software.

## Selected findings

The sparse categorical scenario has 320 observations and seven binary conditioning variables. At a nominal 5% level, the χ² approximation and the within-stratum permutation reference give sharply different rejection rates for G². The calibrated rates use 100 independent reference nulls to set a threshold and fresh null datasets to measure its attained size. [Categorical results](results/extension-categorical/accuracy/metrics.csv)

| Test | Nominal null | Nominal alternative | Calibrated null | Calibrated alternative |
| --- | ---: | ---: | ---: | ---: |
| Asymptotic G² | 159/160 | 80/80 | 14/160 | 31/80 |
| Permutation G² | 9/160 | 24/80 | 10/160 | 29/80 |
| Weighted U-statistic CI (wUCI) | 10/160 | 9/80 | 8/160 | 8/80 |

In the transformed copula case with 144 observations and two conditioning variables, nominal 5% null rejection was 31/160 for FastKCI and 6/160 for KCI. With independent null calibration, the counts were 10/160 and 7/160. On the directional alternative at those calibrated operating points, rejection was 11/80 for FastKCI and 74/80 for KCI. In the mixed case, CIml rejected 52/80 graded and 4/80 symmetric alternatives at a calibrated null rejection count of 12/160. [Accuracy results](results/extension-accuracy/accuracy/metrics.csv)

At 1,536 observations and five conditioning variables, empirical-bandwidth KCI took a median 5.41 seconds and 317 MiB of peak resident memory. The causal-learn 0.1.4.8 FastKCI port took 10.03 seconds and 156 MiB. Each median uses five fresh null datasets on one logical CPU of an Intel Xeon Gold 6342. KCI uses a gamma approximation, and the FastKCI port draws 5,000 spectral null samples. [Cost quantiles](results/extension-cost/cost/metrics.csv) · [Scaling figure](results/extension-cost/timing.pdf)

In the mixed dispersion alternative, the oracle conditional randomization test had 20.0% power when resampling the binary endpoint and 24.2% when resampling the continuous endpoint. The paired difference was 4.2 percentage points with a Monte Carlo standard error of 1.2 points across 600 datasets. At nominal 5%, rejection under the null was 4.0% and 4.8% across 1,000 paired datasets. [Endpoint-order comparison](results/endpoint-order/summary.csv)

## Comparison design

- Methods within a scenario see the same generated datasets. Each suite fixes endpoint order, test configurations, and seeds. The six-method suite draws fresh samples from existing data-generating mechanisms.
- Nominal accuracy uses the stated significance level. Size-matched power uses independent reference nulls and conservative p-value ranks with ties. Summaries include attained size, paired uncertainty, and rejection bounds that account for failed calls.
- The budgeted development search admitted no configuration under its size screen. The holdout evaluates the recorded defaults and sensitivity settings. The method records flag oracle diagnostics that use known conditional distributions.
- The single-CPU cost workload includes conversion, backend loading, model fitting, and resampling. Cold calls report wall time, process CPU time, and peak worker resident set size (RSS). Case and replicate shards can run in parallel.

[Comparison protocol](docs/protocol.md) · [Experiment independence checks](docs/experiment-checks.md) · [Implementation checks](docs/implementation.md)

## Run or inspect the benchmark

The extension evaluates BLITZ, FastKCI, CIml, conditional distance covariance, wUCI, and the mixed conditional Gaussian LRT alongside applicable existing comparators.

The [quickstart](docs/reproduction.md#quickstart) runs 24 cold calls and 24 calls with reusable workers using Python, NumPy, and SciPy. The guide gives installation and replay commands for the full suites, including R and compiled backends.

| Workload | Fixed design | Results |
| --- | --- | --- |
| Original holdout | [Holdout suite](suites/holdout-frozen.json) | [Summaries, figure, and verification](results/holdout-frozen/) |
| Six-method accuracy comparison | [Five scenarios and 11,700 completed calls](suites/extension-frozen.json) | [Original full run and verification](results/extension-accuracy/) · [Corrected categorical results](results/extension-categorical/) |
| Cold resource profile | [286 completed calls](suites/extension-cost.json) | [Original resource profile and verification](results/extension-cost/) · [Corrected categorical timings](results/extension-categorical/cost/metrics.csv) |
| Causal discovery | [Fixed queries and adaptive search on small graphs](results/verification/graph-configs.json) | [Binary PC-Stable](results/graph-binary/) · [Permutation G² replay](results/extension-categorical/binary-corrected/graph-metrics.csv) · [Mixed PC-Stable](results/graph-mixed/) · [Latent FCI](results/fci-identity/) |

Use the corrected categorical tables for permutation G² accuracy and timing. The main accuracy datasets use i.i.d. observations and scalar endpoints. Read rejection rates within each data-generating mechanism and compare runtime within a common execution mode and platform.
