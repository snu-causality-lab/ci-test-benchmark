# Direct effects and correlated innovations with a common parent

The [shared-parent comparison](../results/shared-parent/README.md) and [fixed graph queries](../results/frequency/selector/README.md) produced different orderings of kernel ridge GCM and median KCI. We already know both sets of outcomes. Use all 24 configurations with 256 observations, three conditioning variables and frequency 1.6. Reuse the 1,000 reference and 1,000 evaluation nulls and the original 500 positive and 500 negative alternatives.

Let g(t) = sin(1.6t) + .7(cos(t) − exp(−.5)) and m(t) = .85g(t). The conditioning variables A, B, C and errors U, V are mutually independent standard normals. Set X = m(A) + U. Keep all five draws and the method seeds from the corresponding sign of the earlier study.

* Correlated innovations use Y = m(A) + ρU + √(1 − ρ²)V with ρ = ±.20.
* Direct effects use Y = m(A) + βg(X) + V with β = ±.55. This is the lower end of the absolute edge weights in the [graph design](../suites/nonlinear-graphs.json). Fix it without targeting any method's power.

The direct alternative changes the conditional mean and variance of Y given A. It has no prescribed conditional correlation. The alternatives differ in strength and functional form. Both signs have their own draws.

## Analysis

Report native and inclusive null rank rejection at .05, errors, CPU and elapsed time, peak worker memory and warnings. For each sign and alternative, compare GCM .0001 minus median KCI on paired datasets. The four calibrated power differences are primary. Use pointwise and Bonferroni-adjusted percentile intervals across the four differences. Resample reference and evaluation draws 2,000 times as in the original study, sharing indices between configurations and corresponding alternatives. Other comparisons are descriptive. Check earlier counts and probe new calls. Keep failures in the denominator and withhold incomplete comparisons.

Use 100 single-CPU blocks, ten samples per block. Shuffle all 24 configurations per sample with the original order seed. Retain the 60 CPU-second ceiling for the GP fit.
