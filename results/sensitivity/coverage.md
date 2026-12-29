# Which CI test settings have we varied?

The [25 method pages](../../docs/ci-tests/README.md#compare-configurations) cover 38 configurations. **Five methods share a four-setting study.** Four other pages describe narrower checks. Thirteen have no controlled comparison of tuning choices here. Three use a fixed procedure with no user tuning in this benchmark. Some studies cover only one implementation on a page.

The [shared-parent experiment](../shared-parent/README.md) repeats all five grids with a common nonlinear cause. It uses separate null splits for calibration and evaluation and reports power against positive and negative conditional correlations. The [direct-effect comparison](../shared-parent/direct/README.md) changes the dependence between X and Y on the same draws. For graph search, compare [ten configurations](../frequency/settings/README.md) and [new graphs with monotone effects](../frequency/monotone/README.md).

## The same four designs

Each cell shows the lowest and highest observed **native Type I error** across four settings of the same method. The nominal level was 5%. All 20 configurations used the same 160 null datasets per column, each with 160 observations. The extremes were selected after seeing the rates. Small differences may reflect Monte Carlo variation. These descriptive ranges exclude sampling uncertainty. We round percentages to two decimal places, with ties rounded up.

| Method | Heteroskedastic | Nonlinear | Copula | Tails |
| --- | ---: | ---: | ---: | ---: |
| [RCoT](../../docs/ci-tests/rcot.md) | 8.13%–15.00% | 9.38%–100.00% | 35.63%–100.00% | 8.75%–22.50% |
| [RCIT](../../docs/ci-tests/rcit.md) | 8.13%–20.00% | 16.88%–100.00% | 26.88%–100.00% | 10.63%–19.38% |
| [GCM, kernel ridge](../../docs/ci-tests/gcm.md) | 6.25%–7.50% | 5.00%–11.25% | 6.25%–100.00% | 9.38%–100.00% |
| [CRT, local KDE](../../docs/ci-tests/crt.md) | 13.13%–15.63% | 6.88%–10.63% | 7.50%–10.00% | 11.88%–13.13% |
| [KCI](../../docs/ci-tests/kci.md) | 6.88%–8.13% | 10.00%–16.88% | 6.88%–16.25% | 10.63%–12.50% |

[Every rate, interval, power and cost](../budget-scale/rates.csv) · [Selection on separate development data](../budget-scale/README.md) · [Mechanisms and settings](../../suites/budget-scale.json)

## How to read the four settings

The first setting is the default for this experiment. For each row below, read the next table in the same setting order.

| Method | What varies | Default | 2 | 3 | 4 |
| --- | --- | ---: | ---: | ---: | ---: |
| RCoT | Z features | 100 | 25 | 50 | 200 |
| RCIT | Z features | 100 | 25 | 50 | 200 |
| GCM, kernel ridge | Penalty | 0.001 | 0.0001 | 0.01 | 0.1 |
| CRT, local KDE | Neighbor exponent | 0.5 | 0.3 | 0.7 | 0.9 |
| KCI | Bandwidth rule | empirical | median | median_xy | median_z |

The local CRT uses `max(2, ceil(training_size ** exponent))` neighbors. KCI uses empirical widths or the median rule for all kernels, the joint and Y kernels alone, or the Z kernel alone.

### Native null rejection on the transformed copula

| Method | Default | 2 | 3 | 4 |
| --- | ---: | ---: | ---: | ---: |
| RCoT | 35.63% | 81.25% | 36.88% | 100.00% |
| RCIT | 26.88% | 63.75% | 33.13% | 100.00% |
| GCM, kernel ridge | 10.00% | 6.25% | 73.75% | 100.00% |
| CRT, local KDE | 9.38% | 10.00% | 7.50% | 7.50% |
| KCI | 14.38% | 6.88% | 16.25% | 6.88% |

At n = 160, RCIT and RCoT with 200 conditioning features each rejected all 160 null datasets. The experiment keeps the Python implementation fixed. It does not isolate the source of overrejection. The [comparison at n = 1,000](README.md#random-features-at-1000-observations) also tested the authors’ R code with 25 and 100 features.

A near-5% entry on this design gives no guarantee for another mechanism. Compare [calibrated power and the authors’ R implementations](README.md), [paired GCM and RCoT at two sample sizes](../paired-grid/size/README.md) and [regression model selection](../paired-grid/model/README.md). KCI also has a [40-setting experiment](../kci-dimension/README.md). Its broader coverage gives more opportunities to find extreme results.

## Narrower comparisons

| Method | What changed |
| --- | --- |
| [Stratified likelihood-ratio G²](../../docs/ci-tests/g2.md) | Chi-square versus within-stratum permutation reference. The permutation count stayed fixed. |
| [Fourier Feature Conditional Independence (FFCI)](../../docs/ci-tests/ffci.md) | Ridge multiplier and slopes on mixed data. A separate continuous study permuted Z at a fixed seed. |
| [SplitKCI](../../docs/ci-tests/splitkci.md) | 199 versus 1,999 wild draws with the same half split. |
| [MXM symmetric mixed regressions](../../docs/ci-tests/mxm.md) | Raised a weight limit on one failed fit. This checks completion alone. |

## Settings without a controlled comparison

Each row describes the configuration we ran. A package can choose settings internally even if the benchmark never varies the rule. Absence of a sweep leaves sensitivity unknown.

| Method | Recorded settings |
| --- | --- |
| [Basis-function likelihood-ratio test (BF-LRT)](../../docs/ci-tests/bf-lrt.md) | Basis truncation 2 and ridge 1e-6 |
| [BLITZ](../../docs/ci-tests/blitz.md) | Author defaults with internal out-of-bag node-size selection |
| [CIml](../../docs/ci-tests/ciml.md) | Author model and preprocessing grid, 1,000 swaps per fold, 10 folds through n = 1,000 |
| [CMIknn](../../docs/ci-tests/cmiknn.md) | Estimation fraction 0.2, five shuffle neighbors, 199 permutations |
| [CMIknnMixed](../../docs/ci-tests/cmiknnmixed.md) | MSinf, estimation fraction 0.2, five shuffle neighbors, 199 permutations |
| [Conditional distance covariance](../../docs/ci-tests/conditional-distance-covariance.md) | Package Gaussian bandwidth rule and 99 bootstrap draws |
| [FastKCI](../../docs/ci-tests/fastkci.md) | Mixture size, partition draws, empirical kernel widths, ridge, spectral draw count |
| [GFCM](../../docs/ci-tests/gfcm.md) | Published spline, feature, and block-calibration defaults |
| [MixCIT analytic reference](../../docs/ci-tests/mixcit.md) | Automatic neighborhood size and polynomial degree, RBF or equality outcome kernel |
| [Mixed Randomized Conditional Independence Test (MRCIT)](../../docs/ci-tests/mrcit.md) | Author settings with 100 Z features and 10 XY features, no downsampling |
| [Self-Discrepancy Conditional Independence Test (SDCIT)](../../docs/ci-tests/sdcit.md) | Median RBF widths, 1,000 half-sample null draws, optional Blossom V backend |
| [Weighted generalised covariance measure (WGCM)](../../docs/ci-tests/wgcm.md) | Fixed sign weights and 499 null simulations |
| [Weighted U-statistic CI (wUCI)](../../docs/ci-tests/wuci.md) | Author weights and 199 Monte Carlo tables |

## No tuning in the registered procedure

[Conditional Gaussian likelihood-ratio test (micd)](../../docs/ci-tests/cg-lrt.md) · [Degenerate Gaussian likelihood-ratio test (DG-LRT)](../../docs/ci-tests/dg-lrt.md) · [Fisher Z](../../docs/ci-tests/fisher-z.md)

These procedures still have assumptions and implementation choices. In graph discovery, the search threshold, conditioning order and stopping rules also affect results. Those choices are separate from fitting a CI test.

[Regenerate this page](../../extension/tuning_coverage.py) with `python -m extension.tuning_coverage NEW_FILE.md`.
