# Does a calibrated KCI cutoff transfer to a different null model?

**A KCI setting with almost no native power still separated many nulls from alternatives.** This was visible when we calibrated it on independent null draws from the same design. Changing the design of the reference draws could undo that calibration.

We reused the [22 KCI settings](../kci-conservative/README.md) and [Fisher Z with all covariates](../kci-controls/README.md). Changing one coefficient increases marginal covariance from 0.03 to 0.33 under conditional independence. Both designs have 256 observations and 100 covariates. Each alternative adds an innovation correlation of +3/16.

[All rejection counts and cutoffs](rates.csv) · [Paired differences](contrasts.csv) · [Run record](summary.json) · [Code](../../extension/kci_rank_transfer.py)

## The same p-values with three decision rules

The example uses half the median width for Z, ridge 0.001 and a Gamma approximation (`narrow_0.001_gamma`). We chose it after seeing low [native power](../kci-conservative/overview.csv) and the [earlier calibrated results](../kci-dimension/rates.csv). Each cell gives **Type I error / power** in percent at nominal 5%.

| Rule | Near cancellation | Reinforcement |
| --- | ---: | ---: |
| Native p-value | 0.0 / 0.05 | 0.0 / 0.30 |
| Calibrate on nulls from the same design | 5.4 / 50.10 | 5.3 / 61.35 |
| Calibrate on nulls from the other design | 1.4 / 30.00 | 15.1 / 79.75 |

With matching reference draws, power rose by 50.05 percentage points [44.70, 55.95] and 61.05 points [55.25, 66.90] over the native rule. The higher 79.75% rejection rate after transfer came with 9.8 points more null rejection [6.2, 14.0] than under matched calibration. It cannot be interpreted as higher power at the same size.

## How common was the change?

* Using cancellation references under reinforcement, **20 of 22** KCI settings rejected 15.1–61.5% of evaluation nulls. The other two used doubled Z width and ridge 0.1, and rejected 6.2% and 6.3%.
* In the opposite direction, the same 20 rejected 0–1.4%. The two exceptions rejected 4.4% and 4.5%.
* With matching references under reinforcement, 21 settings rejected 4.4–6.6%. Balanced KCI with doubled Z width, ridge 1 and a spectral reference rejected none. In that case 95 reference p-values tied at the minimum of 0.001. The inclusive rank rule cannot reject at that boundary.
* Fisher Z rejected 6.4% of evaluation nulls with its own p-values and 7.8% after either calibration, in both designs. Estimating a cutoff can introduce sampling variation even in a correctly specified model.

These counts describe correlated configurations chosen using the earlier linear screen. They do not estimate a frequency for KCI in general. An analyst would need a credible simulator for the relevant null distribution to use matched calibration.

## Sampling and uncertainty

For each design the first 1,000 archived null draws set a cutoff and the last 1,000 evaluate it. The native comparison uses those same evaluation draws, so its null rate can differ from the earlier 2,000-draw estimate. We used all 2,000 separate alternatives. The reference and evaluation indices stay disjoint when switching designs. All 184,000 answers were already public. This split and analysis are retrospective.

The calibrated p-value is one plus the number of reference values less than or equal to the observed p-value, divided by 1,001. We reject strictly below the 50th smallest reference value. The code checks both calculations. The spectral algorithms also draw their own random numbers within each design.

The tables give pointwise 95% Wilson intervals for native rates. For calibrated rates and paired differences we used 2,000 percentile bootstrap samples, resampling reference, evaluation null and alternative draws separately, preserving pairs across configurations and designs and estimating new cutoffs each time. An interval that collapses at a boundary reflects the observed resamples. It cannot rule out a nonzero population rate.

[Reproduce from the two release archives](../../docs/diagnostics-replay.md#additional-comparisons)
