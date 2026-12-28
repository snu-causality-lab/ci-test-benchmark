# How much does cancellation matter for KCI?

This follow-up was designed after inspecting [the earlier replication](../results/kci-dimension/README.md). The [manifest](../suites/kci-controls.json) fixes a new simulation and a separate analysis of archived tuning data. Neither changes the original comparison grades.

## A paired change in linear means

Generate 256 observations per dataset with 100 independent standard normal covariates. Only the first two, A and B, enter the means. With independent standard normal innovations E and F, set X = mX + E and Y = mY + ρE + √(1 − ρ²)F. Use ρ = 0 for the CI null and 3/16 for the alternative. Each design gets 2,000 null and 2,000 alternative datasets. The null and alternative streams are separate.

| Design | mX | mY | Marginal covariance under the CI null |
| --- | --- | --- | ---: |
| Cancellation | 0.6A − 0.3B | 0.3A + 0.5B | 0.03 |
| Reinforcement | 0.6A − 0.3B | 0.3A − 0.5B | 0.33 |
| Curved | sin(2A) + 0.4AB | cos(B) + 0.4AB | 0.16 |

Share A, B, the other 98 covariates and both innovations across the two linear designs. Changing the sign preserves the marginal variances, signal variances and conditional residual distribution. It changes the alignment of the two regression vectors. Use a separate stream for the curved comparison, which changes several properties at once. Do not interpret the comparison with curved means as an isolated effect of nonlinearity.

Keep the [five KCI configurations](kci-replication-plan.md) fixed. Add two-sided Fisher Z using no covariates, the two known active covariates or all 100. The first is a negative control for conditioning. Its null hypothesis of zero marginal correlation is false even at ρ = 0. The second receives privileged information. The third has the same covariates as KCI. Linear partial correlation need not vanish under the curved CI null. Report rejection probabilities for all controls without counting them as new rated CI tests.

The primary contrast for each setting is the change in rejection probability under the CI null from cancellation to reinforcement. Also report the corresponding alternative contrast and paired differences from marginal Fisher Z within each design. Use a nominal 5% cutoff, Wilson 95% intervals and 2,000 paired percentile bootstrap resamples for differences, sharing indices within each paired sample. Report discordant decisions. Intervals are pointwise. Differences are descriptive, with no selection, multiplicity-adjusted claims or reference calibration. Similar rejection rates alone cannot identify how a method uses Z.

Report completed calls, failure bounds over all scheduled calls, timing, worker peak RSS and warnings. Suppress paired estimates on incomplete pairs of streams. Use one CPU and one numerical thread per task, randomize method order and start a fresh worker per method and block of 40. Verify dataset hashes independently and check for overlap with both prior draws and replication draws.

## Repeating the entire selection rule

Use only the archived [40-setting grid](kci-dimension-plan.md) for this analysis. Repeat the published choice 2,000 times per case by resampling development datasets with replacement within each split. Keep indices paired across settings and across dimensions sharing a mechanism. Use separate draws for the two mechanisms and independent indices by split. Each resample has 160 development nulls, 80 stronger local and 80 localized alternatives. Require complete calls and 4–12 null rejections, then maximize pooled native rejection on the alternatives. Use manifest order for ties and the original baseline when no candidate qualifies.

For each native evaluation rate, compare the original estimate with three distributions obtained by varying the evaluation sample alone, the development sample alone and both independently. Keep the 240 draws per evaluation split. Report each alternative, the equal mix of the two development effect types on evaluation, selection and fallback frequencies, and the frequency of null estimates in the descriptive 2.5–7.5% band. Use empirical means and central 95% ranges. Preserve pairing when counting cases in the band. The procedure needs labeled simulations from the target mechanism. These resampling distributions describe sensitivity to the available data. They are not confidence intervals for the optimal setting or estimates of transfer to new mechanisms.

## Dependence of power grades on design choice

Cross-reference the existing [bootstrap and omission tables](../results/rating-stability/README.md). Among overall grades supported by at least two designs that repeat at least 80% of the time, count those that survive every single contributing design omission. Report changes and loss of a grade separately. This is a post hoc descriptive summary. Keep the published grading rules, data and original grades fixed.
