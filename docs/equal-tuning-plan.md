# Comparing three CI tests with four settings each

How much do KCI, RCoT and kernel ridge GCM gain from tuning on the same simulated population? The [earlier dimension study](kci-dimension-plan.md) explored 40 KCI settings. Here each method receives the same number of candidates and development datasets. Computation time can differ. The [schedule](../suites/equal-tuning.json) reuses previously inspected data, so the results describe sensitivity to the tuning rule on these designs.

## Candidate settings

Use the four choices for each method from the [earlier tuning study](../suites/budget-scale.json) in their original order. The first setting is the baseline for each method.

| Method | Settings in order |
| --- | --- |
| KCI, causal-learn 0.1.4.8, Gamma approximation | Empirical widths, median widths, median for (X, Z) and Y only, median for Z only. Unchanged widths use the empirical rule. |
| RCoT, causal-learn 0.1.4.8 | 100, 25, 50 or 200 random features for Z. Use five features for the other maps. |
| GCM with kernel ridge regression | Average-loss penalties of 0.001, 0.0001, 0.01 or 0.1. Use the median distance for the Gaussian kernel width. |

The KCI baseline differs from the dense median implementation in the [original challenge](../results/challenge-v2/README.md). This comparison excludes the dense grid and the separate Gaussian process pilot. Equal candidate counts leave the ranges and kinds of settings specific to each test.

## Selection and evaluation

Use [cases 0–7](../suites/challenge-v2.json) at n = 256 with linear or curved means, two active covariates and 0, 18, 48 or 98 irrelevant ones. The observations match the [KCI dimension study](../suites/kci-dimension.json), including its separate development and evaluation seeds. Within each mechanism, dimensions share endpoints and the first conditioning columns. For each dataset all four RCoT settings start from the same random seed as the 100-feature setting.

Within each case, evaluate every candidate on 160 development nulls and 80 draws per alternative. The development alternatives have innovation correlations of 3/√n everywhere or 0.75 in the upper tenth of the first covariate and zero elsewhere. Require all 320 calls to succeed and 4–12 native null rejections at 5%, inclusive. Maximize the pooled number of alternative rejections, breaking ties by grid order. Record a fallback to the first setting if none qualify. This rule requires labeled simulations from the target mechanism.

Use 240 independent reference nulls, 240 evaluation nulls and 240 draws per alternative. Evaluation also includes the weaker correlation of 1.5/√n. Report native results at 5% first. Report separate calibration by the inclusive rank of each p-value among the reference nulls, counting ties against rejection. Compare power alongside attained Type I error. Retain failures in the schedule, report missing-answer bounds and omit calibration for incomplete references. Suppress paired estimates on incomplete streams.

Compare each selection with its baseline and compare selected methods in pairs. Use 2,000 paired bootstrap samples with shared indices across methods and independent samples for each stream. Give pointwise percentile intervals both with settings held fixed and with selection repeated on resampled development data. A candidate with incomplete development data remains ineligible. These intervals describe the specified designs and draws.

## Cost and execution

Each method uses 1,280 development calls per case. Include failures and all four settings in the cost. Separate development from reference and evaluation. Report CPU and wall time for method calls, warning counts and peak worker RSS. The worker runs one setting per shard. Call times exclude dataset generation and worker startup. The high-water memory measure includes imported libraries.

On a Linux compute allocation, bind one CPU and limit numerical libraries to one thread. Run `python -m extension.equal_tuning DIRECTORY INDEX` for each index from 0 through 151. Each shard contains 80 datasets and 12 settings, totaling 145,920 calls. Verify input hashes across methods and compare the earlier KCI, RCoT and GCM results on overlapping settings.
