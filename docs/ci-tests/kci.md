# Kernel Conditional Independence (KCI)

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use as a kernel comparison when nonlinear conditional dependence is plausible and dense Gram matrices are affordable. For categorical columns, compare the RBF × equality configuration on a matched typed case.

**Working model or statistic.** Kernel residualization and a Gamma reference. Dense RBF × equality handles categorical columns.

## Evidence from the benchmark

**Strengths.** On sign-changing association at n = 144, empirical causal-learn 0.1.4.8 KCI reached 78.8% calibrated power at 4.4% attained Type I error. On the typed ordinal-response alternative at n = 240, dense RBF × equality KCI reached 95.0% native power at 8.1% Type I error.

**Limitations.** In the continuous tail study at n = 192, empirical causal-learn 0.1.4.8 KCI reached 0.0% and 3.8% calibrated power for tail agreement and switching. The GP configuration took a median warm 10.03 s in the seven-conditioner sign-switch study. The older 0.1.3.8 configuration appears in the Gaussian graph comparison.

[Bandwidth and Gaussian-process sensitivity](../../results/sensitivity/README.md#which-kci-bandwidth-mattered) · [Sign-changing association and tail dependence](../../results/extension-accuracy/accuracy/README.md) · [Continuous and ordinal endpoints](../../results/typed-mixed/accuracy/README.md#continuous-and-ordinal-endpoints) · [Earlier causal-learn version in Gaussian graph runs](../../results/graph-gaussian/README.md)

**Tuning.** In causal-learn 0.1.4.8 at n = 288 with seven conditioners, changing only the conditioning bandwidth rule from empirical to median raised calibrated sign-switch power from 10.0% to 85.0%.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

[`kci_rbf_median`](#kci-rbf-median) · [`kci_causal_learn`](#kci-causal-learn) · [`kci_causal_learn_0138`](#kci-causal-learn-0138) · [`kci_causal_learn_median`](#kci-causal-learn-median) · [`kci_causal_learn_gp`](#kci-causal-learn-gp) · [`kci_rbf_delta`](#kci-rbf-delta)

<a name="kci-rbf-median"></a>

### KCI with median-bandwidth RBF and gamma null

`kci_rbf_median` · NumPy/SciPy · Minimum conditioning variables 0.

standardized (X,Z), Y, Z, separate nonzero median distance widths, unnormalized Gram ridge 0.001, full dense gamma moments, HSIC for empty Z.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [1] | 7.5% | — | — | — |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)

<a name="kci-causal-learn"></a>

### KCI with causal-learn 0.1.4.8

`kci_causal_learn` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian empirical bandwidths, gamma null, no GP, HSIC for empty Z.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [8] | 3.1–31.5% | Variable [12] | 9.8% | +0.8 |

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv)

<a name="kci-causal-learn-0138"></a>

### KCI with causal-learn 0.1.3.8

`kci_causal_learn_0138` · causal-learn==0.1.3.8 · Minimum conditioning variables 0.

Gaussian empirical bandwidths, gamma null, no GP, HSIC for empty Z.

The rating sources have no comparable rows for this configuration.

The [Gaussian PC-Stable results](../../results/graph-gaussian/README.md) include the older causal-learn implementation.

<a name="kci-causal-learn-median"></a>

### KCI with causal-learn median width

`kci_causal_learn_median` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian median bandwidths, gamma null, no GP, HSIC for empty Z.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [4] | 4.2–12.5% | Standard [8] | 39.0% | +6.7 |

<a name="kci-causal-learn-gp"></a>

### KCI with causal-learn GP-tuned Z nuisance fits

`kci_causal_learn_gp` · causal-learn==0.1.4.8 · Minimum conditioning variables 0.

Gaussian empirical endpoint bandwidths, GP-tuned conditioning kernels and ridge penalties, gamma null, default KCI unconditional fallback.

The rating sources have no comparable rows for this configuration.

The [bandwidth sensitivity experiment](../../results/sensitivity/README.md#which-kci-bandwidth-mattered) reports the GP path separately from the rating sources.

<a name="kci-rbf-delta"></a>

### Dense KCI with RBF × equality kernels

`kci_rbf_delta` · NumPy/SciPy · Minimum conditioning variables 0.

Same ridge, statistic and gamma reference as median RBF KCI. nominal and ordinal columns use equality.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [1] | 7.5% | — | — | — |
| Categorical | △ [1] | 8.1% | — | — | — |
| Mixed | × [5] | 5.6–11.2% | Weak [2] | 55.6% | -11.9 |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
