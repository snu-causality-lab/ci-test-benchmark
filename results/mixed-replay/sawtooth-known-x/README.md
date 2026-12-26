# FFCI with known X feature means on sawtooth data

Across fresh sawtooth datasets with a nominal shift, default FFCI rejected **160 of 160** nulls at 5%. Replacing only the X feature regression with its known conditional mean reduced that count to **10 of 160**. Both versions rejected all 80 shifted alternatives. This extends the X-side diagnostic from the [GFCM CC experiment](../gfcm-cc-ffci-factors/README.md) to a second data-generating process.

| Condition | Default FFCI | Known X feature means |
| --- | ---: | ---: |
| Null, no nominal shift | 5/160 | 11/160 |
| Null, nominal shift | 160/160 | 10/160 |
| Alternative, nominal shift | 80/80 | 80/80 |

The shift raised default null rejection by **96.88 percentage points** (paired 95% interval 93.75 to 99.38). With known X feature means, the shift contrast was **−0.63 points** (−4.38 to 3.13). That upper limit is below the 10-point margin specified for near-removal of the shift-related excess. The estimated change in the shift contrast was 97.50 points (93.13 to 101.88). The two known-X null rates were 6.88% without the shift (95% Wilson interval 3.88–11.89%) and 6.25% with it (3.43–11.12%). These rates characterize this oracle intervention with the observed feature maps held fixed. [Rejection rates](metrics.csv) · [Paired contrasts](paired.csv)

## Design

Each dataset has 1,000 observations, a Gaussian conditioner and an eight-level nominal conditioner. The 160 pairs share both conditioners and both Gaussian innovations. The nominal shift adds 0.30 to the means of X and Y in the odd-numbered categories. The quadratic coefficient is zero. The shifted alternatives correlate the innovations at 0.5 and retain the same conditional distribution of X given Z.

Within each dataset, both calculations use the same realized Tetrad feature maps and the default regression for the features of `(Y, Z)`. The intervention replaces the regression for X features with the Gaussian conditional expectation of each realized cosine feature. With frequency `w`, phase `b`, conditional mean `m`, and conditional standard deviation 0.20, that expectation is `exp(−0.20²w²/2) cos(wm + b)`. Both versions use the same statistic and Gamma reference calculation, with the residuals and their fitted reference moments recomputed for the changed X features. The known-X version uses the generator and holds the map's sample-dependent standardization and bandwidth fixed.

## Checks

All 400 datasets and 800 evaluations completed. The reconstructed default statistics and p-values differed from the pinned Tetrad implementation by at most 5.0 × 10⁻¹³ and 1.4 × 10⁻¹⁴, respectively. The [focused test](../../../tests/test_ffci_sawtooth.py) independently integrates Tetrad's cosine map against a Gaussian law using Gauss–Hermite quadrature. A separate implementation regenerated all 400 input hashes and checked the counts, Wilson intervals, and paired shift differences.

[Frozen settings](../../../suites/ffci-sawtooth.json) · [Verification](verification.json) · [Independent check](independent-check.json) · [Reproduce](../../../docs/reproduction.md#replace-the-x-feature-regression-on-sawtooth-data)
