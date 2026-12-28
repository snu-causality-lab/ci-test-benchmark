# Conditional randomization test

[Compare all configurations](README.md) · [Rating rules](README.md#how-to-read-the-ratings)

## When to try it

Use the oracle only when the conditional law of the resampled endpoint is known, as in a benchmark simulation or a known assignment mechanism. For empirical data, consider a fitted variant when you can justify or validate the linear Gaussian, local continuous, or local binary conditional model.

**Working model or statistic.** Resample X from its conditional law given Z, with known or fitted conditional samplers.

## Evidence from the benchmark

**Strengths.** In the short copula holdout at n = 144, the fitted linear Gaussian variant had 4.25% native Type I error and 50.5% native directional power. On the paired binary-dispersion design at n = 240, fitted binary and continuous local variants had native Type I errors of 4.7% and 5.9% and powers of 18.7% and 25.2%, respectively.

**Limitations.** For the short tail-coupling null at n = 192, native Type I error was 10.75% for the Gaussian fit and 12.0% for local KDE, compared with 6.25% for the known-law oracle. The power of each variant also depends on the chosen statistic, including with a known conditional law.

[Fitted and known-law holdout comparisons](../../results/holdout-frozen/summary/metrics.csv) · [Paired change of resampled endpoint](../../results/endpoint-order/summary.csv) · [Binary-dispersion design and assumptions](../../results/endpoint-order/manifest.json) · [Conditional sampler and statistic](../../ci_benchmark/flexible_crt.py)

**Tuning.** The endpoint-order study changes both the resampled endpoint and its fitted conditional model without independently varying neighborhood size or bandwidth.

## Results by configuration and input type

The native Type I error range covers eligible null settings. Calibrated power uses eligible matched comparisons. The difference is in percentage points from the matched family median. Brackets count settings. The [case-level CSV](evidence.csv) gives individual rates, completion counts, and source tables.

**Repeat** shows how often the rating returned in 2,000 paired bootstrap samples. **†** flags a rating based on one design or repeated in fewer than 80% of samples. A high percentage can also reflect consistent overrejection.

**Power grades after omitting one design.** We remove each contributing generator group or fitted network in turn. Fractions count omissions that changed the grade or left too few comparisons (unrated). *Same* means every omission preserved the grade. [Results by design](../../results/rating-stability/omit-design.csv) · [How to interpret the counts](../../results/rating-stability/README.md)

[`crt_gaussian`](#crt-gaussian) · [`crt_local_kde`](#crt-local-kde) · [`crt_local_binary`](#crt-local-binary) · [`crt_oracle`](#crt-oracle)

<a name="crt-gaussian"></a>

### CRT with fitted linear Gaussian X|Z

`crt_gaussian` · NumPy · Minimum conditioning variables 0.

199 resamples, half-split fit, homoskedastic Gaussian X|Z, maximum weighted cross-moment of linear score residuals and their squares. Requires continuous X and numeric Z design.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [4]<br>92.65% repeat | 4.2–11.0% | Standard [6] †<br>45.10% repeat<br>2/2 same | 26.0% | +1.6 |
| Mixed | △ [2] †<br>57.35% repeat | 6.2–9.0% | Standard [2] †<br>12.55% repeat<br>1/1 unrated | 29.4% | +4.7 |

**Power by design.** Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv)

<a name="crt-local-kde"></a>

### CRT with locally estimated continuous conditional density

`crt_local_kde` · NumPy/SciPy · Minimum conditioning variables 0.

199 resamples. same half split and statistic as Gaussian CRT. training-half OLS shift with uniform nearest-neighbor residual weights, k=max(2,ceil(n_train**0.5)) on training-standardized Z, Gaussian response bandwidth k**(-1/5)*max(local residual sample SD, 0.05*global residual sample SD), unconditional KDE for empty or constant Z, same held-out statistic and 199 resamples as Gaussian CRT. continuous X.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | × [4]<br>98.75% repeat | 4.5–12.0% | Standard [2] †<br>55.15% repeat<br>1/1 unrated | 5.0% | -1.1 |
| Mixed | △ [3] †<br>59.65% repeat | 6.2–8.2% | Standard [2] †<br>25.95% repeat<br>1/1 unrated | 24.4% | -0.3 |

**Power by design.** Omitting `tail_coupling` leaves too few comparisons to assign the continuous grade. Omitting `continuous_binary` leaves too few comparisons to assign the mixed grade.

**Measured time and memory.** [Extension fresh-worker trials](../../results/extension-cost/cost/metrics.csv) · [GFCM/FFCI fresh-worker trials](../../results/gfcm-ffci/cost/metrics.csv)

<a name="crt-local-binary"></a>

### CRT with locally estimated binary conditional law

`crt_local_binary` · NumPy/SciPy · Minimum conditioning variables 0.

199 resamples. same half split and statistic as Gaussian CRT. training-half nearest-neighbor Bernoulli probabilities with 0.5 pseudocount per label, k=max(2,ceil(n_train**0.5)) on training-standardized Z, pooled Bernoulli for empty or constant Z, same held-out statistic and 199 resamples as Gaussian CRT. binary X coded 0/1.

The rating sources have no comparable rows for this configuration.

See the [paired endpoint-order comparison](../../results/endpoint-order/README.md) for this fitted binary resampling law.

<a name="crt-oracle"></a>

### CRT with known X|Z

`crt_oracle` · NumPy / DGP sampler · Minimum conditioning variables 0.

199 resamples, known X|Z, same split and score as fitted CRT.

This oracle comparison requires a known conditional law for X given Z.

| Inputs | Native size | Native Type I error range | Calibrated power | Median calibrated power | Median difference |
| --- | --- | --- | --- | --- | --- |
| Continuous | ○ [4] †<br>49.00% repeat | 3.0–6.2% | — | — | — |
| Mixed | △ [6]<br>80.00% repeat | 1.9–5.8% | — | — | — |

**Measured time and memory.** [Typed fresh-worker trials](../../results/typed-mixed/cost/metrics.csv)
