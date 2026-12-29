# KCI settings below and within the original size range

## Question

Which KCI settings show low null rejection in both linear designs, and how much power do they retain? The [earlier comparison](../results/kci-screen/README.md) considered the six settings with native rejection between 2.5% and 7.5% in the cancellation screen. A conservative test may reject fewer than 2.5% of nulls and still detect alternatives. This follow-up reports those settings alongside the original six.

This is a retrospective analysis. We saw the original grid, the six sign comparisons, and additional results for selected configurations before defining the [expanded roster](../suites/kci-conservative.json). The analysis measures sensitivity to the lower endpoint of the screen. It supplies no general selection rule.

## Which results enter?

Use [case 3 of the 40-setting grid](../results/kci-dimension/rates.csv), a linear Gaussian null with 256 observations and 100 conditioning variables. Require complete answers and at most 18 rejections in 240 evaluation draws at the native 5% threshold. Keep all 22 qualifying settings, including 16 with fewer than six rejections. Use the original bandwidths, ridge penalties and null approximations. Ten dense kernel choices each appear with Gamma and spectral references. Two causal-learn configurations use the empirical and median XY rules.

Repeat the [v2.2.0 controls](../suites/kci-controls.json) under cancellation and reinforcement. Each sign has 2,000 null datasets and 2,000 separate alternative datasets with innovation correlation +3/16. The two signs share covariates and innovations. Spectral reference draws use the original sign-specific seeds. The screening draws are independent of these evaluation datasets, which overlap earlier studies.

## Reporting

Show native null rejection and power for every configuration under each sign. Include counts, two-sided 95% Wilson intervals, completion, worst-case bounds and resource measurements. Report the upper endpoint of each null interval beside power. Count how many complete configurations have upper endpoints at most 7.5% on both signs. Treat this as a descriptive check. Intervals are pointwise, and the configurations share data and often the same statistic.

For each split, report reinforcement minus cancellation with the original 2,000 paired bootstrap samples. Omit the contrast when a call fails. Check all 8,000 data hashes against the earlier controls and compare overlapping p-values and decisions. Report the number checked against each archive. Native power can reflect differences in Type I error. The positive alternative alone cannot establish performance for other directions or during graph search.
