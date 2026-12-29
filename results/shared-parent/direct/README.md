# Which dependence does the test detect?

**Kernel ridge GCM with penalty .0001 had higher power than median KCI for correlated innovations and lower power for a nonlinear direct effect.** Both signs gave the same ordering within each alternative. The native results and the results after independent null calibration agree on the direction of all four differences.

[A prediction tested on 48 new graphs](../../frequency/width-prediction/README.md) used the comparison between empirical KCI and the median width on Z alone. It tests whether the direction of one difference transfers to graph recovery.

For the same samples, the [weighted GCM comparison](../weighted/README.md) changes both the regression model and the statistic.

The middle columns give calibrated power in percent. The last two columns give paired GCM minus median KCI differences in percentage points. The approximate simultaneous 95% intervals cover the four calibrated differences.

| Alternative | GCM .0001 | Median KCI | Native difference | Calibrated difference [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| ρ = +.20 | 87.6 | 78.0 | +6.6 | +9.6 [+5.6, +14.1] |
| ρ = −.20 | 84.0 | 66.8 | +15.0 | +17.2 [+11.6, +23.0] |
| β = +.55 | 45.4 | 83.8 | −40.8 | −38.4 [−45.9, −31.6] |
| β = −.55 | 36.6 | 81.4 | −46.0 | −44.8 [−52.8, −36.5] |

For the same 1,000 evaluation nulls, native rejection was 6.0% for GCM and 7.1% for median KCI. After calibration the rates were 5.8% and 5.6%. We selected these two settings after seeing their performance on the correlation alternatives and the graphs. The intervals do not account for this selection. The direct effects reused innovations from the correlation comparison. A [replication with entirely new draws](../repeat/README.md) recovered all four directions with adjusted intervals excluding zero. [Compare all 24 settings](../../../EVIDENCE.md#when-both-endpoints-share-a-nonlinear-parent).

**Why might the ordering change?** GCM tests a mean product of residuals. The correlation alternatives directly change the covariance of the innovations. A nonlinear effect can strongly change the conditional distribution while leaving a smaller average residual product. Both the mechanism and the effect size change in this experiment. The comparison demonstrates sensitivity to the alternative without estimating the contribution of each change.

**Other settings.** RCoT with 50 conditioning features detected 80.2% and 83.6% of the direct effects after calibration. With 200 features these rates were 63.8% and 62.4%. Attained Type I error also differed (6.7% versus 3.8%). For GP KCI the observed powers were 99.4% and 99.0%, with convergence warnings on 751 of 1,000 direct-effect calls. KCI using a median width on Z alone gave 99.4% and 97.8%, with native null rejection of 8.4%. The rates are descriptive and sensitive to calibration.

All 24,000 new calls completed. We verified 144 earlier rejection counts and cutoffs, checked four calls with independent calculations and repeated 44 others. The random feature ports raised deprecation warnings. [Measurement record](summary.json).

## What changed?

Use A, B, C, U and V drawn independently from standard normal distributions. Condition on (A, B, C). With g(t) = sin(1.6t) + .7(cos(t) − exp(−.5)), set m(A) = .85g(A) and X = m(A) + U. We compare three equations for Y.

| Mechanism | Equation for Y |
| --- | --- |
| Conditional null | m(A) + V |
| Correlated innovations | m(A) + ρU + √(1 − ρ²)V, with ρ = ±.20 |
| Nonlinear direct effect | m(A) + βg(X) + V, with β = ±.55 |

The direct effect uses the lower end of the [edge magnitude range](../../../suites/nonlinear-graphs.json). The value was fixed before the new trials. Conditional means, variances and signal strength can all change between alternatives. A coefficient of .55 is not a correlation. The graph generator can also add more parents and PC-Stable can condition on different variables. The comparison cannot attribute a graph error to one specific test decision.

**Which evidence fits the question?** Use the correlation columns for residual association with shared nonlinear means. Use the direct columns for an additive oscillating effect. For a sequence of adaptive tests, check [recall on DAG-defined edges](../../frequency/selector/README.md), [PC-Stable at shared thresholds](../../frequency/settings/README.md) and [orientation errors](../../frequency/settings/orientation/README.md) separately.

## Measurement

The [plan](../../../docs/direct-parent-plan.md) fixes 500 samples per sign and 256 observations per sample. Each sign uses independent draws. The two alternatives for a given sign share the covariates, innovations and method seeds. We reused the [1,000 reference nulls and 1,000 evaluation nulls](../README.md) and [GP extension](../gp/README.md). For each setting, calibrated rejection requires a p-value strictly below the 50th smallest reference value. Native rejection uses p ≤ .05. The same calibration applies to both alternatives and both signs. Calibration requires data from the corresponding null.

We used 2,000 paired bootstrap draws, resampling the reference and evaluation samples separately and recalculating the cutoffs. For the four calibrated GCM .0001 minus median KCI power differences we used a Bonferroni correction. The intervals are approximate. Percentile intervals can collapse at zero or one when no draw changes a decision. The resource table covers only the additional calls. Peak memory is cumulative within a worker.

[Native and calibrated results](rates.csv) · [Paired contrasts](contrasts.csv) · [Costs and warnings](costs.csv) · [Verification](summary.json)

## Reproduction

[Replay the archived measurements](../../../docs/reproduction.md#replay-the-alternative-mechanisms) with the [release files](../../frequency/monotone/SHA256SUMS). To generate fresh trials, use the [single-CPU environment](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run the first command once for each index from 0 to 99. The analysis needs the original shared-parent and GP archives from the replay directory.

```bash
ci_trial extension.direct_parent "$work/direct-raw" "$index"
archives="$PWD/.runs/mechanisms-replay/archives"
ci_trial extension.direct_parent_summary "$work/direct-raw" "$work/direct" "$archives" \
    --pack "$work/direct-parent.tar.gz"
```
