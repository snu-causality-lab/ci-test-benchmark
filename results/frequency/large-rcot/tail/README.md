# Does the HSIC result depend on numerical zeros?

**The marginal screen still reached .9454 adjacency F1 with strictly positive probabilities.** Of 13,680 marginal p-values, 2,291 were zero when computed by subtracting the gamma CDF from one. Direct evaluation of the upper tail returned no zeros. Changing this calculation alone changed **no decision** on the 16 original positive thresholds. Extending the range of positive thresholds changed the selected graph.

| Calculation and candidates | Training choice | Training F1 | Evaluation F1 | RCoT 100 at .10 minus HSIC |
| --- | ---: | ---: | ---: | ---: |
| [Subtraction, including zero](../selected/README.md) | 0 | .9342 | .9459 | −.0054 |
| Direct upper tail, 16 positive cutoffs | $10^{-10}$ | .8991 | .9171 | +.0234 |
| Direct upper tail, 45 positive cutoffs | $10^{-20}$ | .9403 | .9454 | −.0049 |

On the expanded grid the selected cutoff was an interior candidate. It won in 3,771 of 4,000 training resamples. The value $10^{-18}$ happened to yield a higher evaluation F1 of .9467. We kept the training choice. The threshold is specific to a labeled graph model. We would not use it as a significance level for general CI testing.

## Graph recovery with the expanded positive grid

The differences below subtract the separately trained HSIC screen from each fixed PC-Stable procedure. The comparison grants HSIC labeled training graphs. Each graph receives the same weight.

| Procedure | α | Mean adjacency F1 | Difference [simultaneous 95% interval] |
| --- | ---: | ---: | ---: |
| RCoT 25 | .05 | .9195 | −.0260 [−.0409, −.0110] |
| RCoT 25 | .10 | .9289 | −.0165 [−.0322, −.0009] |
| RCoT 100 | .05 | .9247 | −.0207 [−.0360, −.0054] |
| RCoT 100 | .10 | .9405 | −.0049 [−.0205, +.0106] |
| Kernel ridge GCM .001 | .05 | .7671 | −.1784 [−.1976, −.1592] |
| Kernel ridge GCM .001 | .10 | .7782 | −.1673 [−.1854, −.1491] |
| Empirical KCI | .05 | .9794 | +.0340 [+.0220, +.0460] |
| Empirical KCI | .10 | .9679 | +.0225 [+.0107, +.0342] |

The interval for RCoT 100 at .10 includes both a loss and a gain. Empirical KCI scored higher at both thresholds on this graph model. [All contrasts under both grids](contrasts.csv)

## What changed in the calculation?

The [registered adapter](../../../../ci_benchmark/methods.py) uses causal-learn 0.1.4.8 for the initial HSIC tests. Its gamma approximation returns one minus the cumulative distribution function (CDF). A CDF can round to one while a small positive tail probability is still representable. We kept the same kernel widths, HSIC statistic and fitted gamma parameters. We also computed the upper tail directly using the survival function (SF).

This [retrospective analysis](../../../../docs/hsic-tail-plan.md) uses the same 24 training and 48 evaluation graphs at n = 1,024, 20 variables and frequency 1.6. We first use the original 16 positive candidates. Then we [extend the grid](thresholds.csv) to 45 positive candidates down to $10^{-300}$. The winner maximizes training mean adjacency F1, with the first candidate breaking ties. A threshold is a tuning parameter for skeleton recovery here. The quality of the gamma approximation as a probability model at extreme thresholds remains untested.

The [PC-Stable searches](../README.md) retain their original first steps. Intervals use the [same paired graph resampling](../selected/README.md#what-the-baseline-gets-to-see) with training selection repeated 4,000 times. Each grid has a separate approximate simultaneous 95% correction across eight differences. We designed this check after seeing earlier outcomes on these graphs. No new graph identities enter the evaluation.

## Reproduce

Use the [single-CPU setup](../../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) with the recorded causal-learn source. Run one [worker](../../../../extension/hsic_tail.py) per index from 0 to 71. Then run the [analysis](../../../../extension/hsic_tail_summary.py) once for packing and once for verification.

```bash
ci_trial extension.hsic_tail "$work/tail-raw" "$index"
# After all 72 blocks finish
ci_trial extension.hsic_tail_summary "$work/tail-raw" "$work/tail" --pack "$work/tail.tar.gz"
ci_trial extension.hsic_tail_summary "$work/tail.tar.gz" "$work/check-tail" --verify-dir "$work/tail"
```

The [record](summary.json) identifies the source and the original archive on the compute cluster. The verifier reconstructs every graph sample, recalculates both probabilities from each saved fit, repeats one registered backend call per graph and compares all 1,224 original graph scores and edge counts at the earlier 17 thresholds. New runs change resource measurements and archive hashes. [Per-graph scores](graphs.csv) · [Numerical checks and costs](diagnostics.csv)
