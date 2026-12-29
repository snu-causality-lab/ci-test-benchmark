# How do the parent function and search threshold affect PC-Stable?

**Use ω = 1.6 to investigate edge losses.** When we [extended the HSIC grid below .01](baseline/lower/README.md), the advantage of empirical KCI over stopping at the marginal step fell from .052 to .003 [−.019, +.025] at n = 256. The large KCI–GCM difference alone does not justify choosing a CI test for other graphs.

[RCoT at n = 1,024](large-rcot/README.md) · [A prediction on 48 new graphs](width-prediction/README.md) · [Lower HSIC thresholds](baseline/lower/README.md)

[How much did conditioning add?](baseline/README.md) · [Stopping after HSIC on tanh graphs](monotone/screen/README.md) · [Selection by pilot searches](pilot/README.md)

[Fresh graphs with monotone effects](monotone/README.md) · [Test a choice made on training graphs](selector/README.md) · [Check marginal HSIC detection](settings/marginal/README.md)

[Compare ten settings](settings/README.md) on the same graph searches at n = 256. The median KCI rule came closer to nominal size than empirical KCI on the fixed nulls at both frequencies, but improved adjacency F1 only at ω = 0.4.

**The ordering depends on the KCI configuration, the parent function, sample size and α.** At n = 256 and ω = 0.4, [switching to balanced KCI](balanced/README.md) changed the F1 difference from GCM at α = .10 from −.029 to +.027. At n = 1,024, both KCI configurations retained more true edges and more false edges than GCM at that frequency. GCM had higher adjacency F1. At 1.6 both configurations led GCM across both sample sizes and thresholds.

Higher adjacency F1 can accompany many false rejections. At n = 256 and ω = 1.6, balanced KCI rejected [58 of 90 fixed order-three nulls with a common parent](nulls/README.md) at α = .05. Empirical KCI rejected 9. See [a separate common-parent simulation](../shared-parent/README.md) and the [cross-validated GCM comparison](cv/README.md).

At ω = 0.4 and n = 256, GCM with cross-validated penalties led fixed GCM by .012 at α = .05 and .010 at α = .10. Balanced KCI still led both. These findings describe adjacency F1 for the tested configurations. Results on [fixed nulls by order and shared parent](nulls/README.md) show why F1 alone cannot establish that the conditional tests have controlled size.

**The original comparison uses empirical KCI at n = 256.** With thresholds selected on training graphs, kernel ridge GCM had higher adjacency F1 at ω = 0.4. The interval included zero at 0.8. Empirical KCI had higher adjacency F1 at 1.6. Calling the model nonlinear is insufficient to choose between these tests.

At a common α = .01, the point estimate at ω = 0.4 favored KCI. See [all six thresholds](shared-alpha/README.md). In a [paired extension to 1,024 observations](size/README.md), GCM led at 0.4 and KCI at 1.6 with common thresholds .05 and .10. At 1.6 and α = .10, the mean adjacency F1 difference fell from +.297 to +.190. The median search took 35.9 minutes for KCI and 72 seconds for GCM.

The [fixed-query experiment](queries/README.md) tests d-separation questions chosen without looking at the data. At n = 256, α = .05 and ω = 0.4, mean null rejection across the 48 evaluation graphs was 7.25% for empirical KCI and 4.88% for kernel ridge GCM. The two procedures rejected 92.90% and 93.21% of the sampled direct-edge queries. An adaptive search tests a different mix of conditioning sets.

The same 72 labeled graphs, edge weights and Gaussian innovations generate all three datasets per graph. A parent x contributes its weight times

$$
\sin(\omega x) + 0.7\left(\cos x - e^{-1/2}\right).
$$

The original study used ω = 1.6. Here we also use 0.4 and 0.8. The graphs have 20 nodes, n = 256 and a maximum conditioning order of three. Both searches use the same HSIC implementation for marginal queries. They differ in their conditional test, empirical causal-learn KCI or kernel ridge GCM with penalty .001.

[Design and limits](../../docs/frequency-plan.md) · [Individual searches](trials.csv) · [All thresholds and timings](fixed.csv) · [Selected thresholds](selection.csv) · [Paired comparisons](contrasts.csv)

The [Fisher Z comparison](fisher/README.md) adds a third procedure to the same searches. At the lowest frequency, the mean adjacency F1 difference between GCM and Fisher Z was only .004 [−.007, +.028].

## Choosing a threshold

We chose α separately for each test and frequency by mean adjacency F1 on 24 training graphs. We then evaluated both choices on the other 48 graphs. Intervals below are paired 95% percentile intervals over 4,000 bootstrap samples of graphs within each density, with training selection repeated. All three frequencies share graph IDs in every resample.

[![KCI minus GCM adjacency F1 and paired intervals at six thresholds and both training choices](adjacency.svg)](contrasts.csv)

| ω | Selected α, KCI / GCM | KCI F1 | GCM F1 | KCI minus GCM [95% interval] |
| ---: | ---: | ---: | ---: | ---: |
| 0.4 | .10 / .20 | .832 | .869 | −.037 [−.050, −.013] |
| 0.8 | .10 / .10 | .912 | .903 | +.009 [−.005, +.021] |
| 1.6 | .10 / .30 | .906 | .629 | +.277 [+.256, +.300] |

Separate thresholds change the first step. At ω = 0.4, HSIC removed 116 true edges for KCI at .10 and 70 for GCM at .20. At ω = 1.6 the counts were nine at .10 and one at .30. The [shared-threshold comparison](shared-alpha/README.md) holds the initial skeleton fixed and gives simultaneous intervals across all 18 fixed comparisons.

Both tests chose .10 at every frequency on the original grid of .01, .05 and .10. At that threshold the differences were −.029, +.009 and +.297. The reversal was already present. The expanded grid added .20, .30 and .50. All six selected thresholds are now interior. At ω = 1.6, the GCM choice of .30 repeated in 87.75% of training resamples. Relative to the original grid, the KCI advantage decreased by .020 (expanded minus original, −.020 [−.038, .000] with reselection).

At ω = 0.4 the choice can also change with the threshold itself. At a fixed .01, KCI led by .018 [.001, .035]. At .10, GCM led by .029 [.013, .044]. The intervals describe individual comparisons. We did not adjust them for searching across frequencies or thresholds.

**Why a change in α requires new searches.** Larger α makes a given p-value less likely to remove an edge. It can also leave more neighboring nodes available for subsequent conditioning sets. Every threshold therefore starts a fresh search. The largest thresholds probe graph recovery and have no interpretation as 5% CI tests.

At ω = 1.6, [GCM removed 694 true edges at order one](../residual-signal/README.md) when α was .10. Of these, **349** had a stopping p-value at or below .30. Only **108** of the 694 appeared in the final skeleton after rerunning with .30.

| New α | Original p ≤ new α | Same query reached | Same query reached and rejected CI | Survived order one | In final skeleton |
| ---: | ---: | ---: | ---: | ---: | ---: |
| .20 | 242 | 638 | 234 | 115 | 62 |
| .30 | 349 | 635 | 341 | 195 | 108 |
| .50 | 472 | 632 | 454 | 304 | 196 |

Across all pairs, moving from .10 to .30 added 151 true edges and removed three, for a net increase from 660 to 808. False positives rose from 129 to 367. Mean adjacency F1 rose from .609 to .629, while unshielded collider F1 fell from .251 to .225. This comparison includes changes outside the 694 original deletions.

[Same-edge counts](transitions.csv) · [Selection frequencies](frequencies.csv) · [Change in the paired contrast](changes.csv)

## Costs and collider decisions

A high adjacency F1 does not imply that the collider decisions are compatible. [Replaying the orientation steps](orientation/README.md) with every recorded collider decision fixed gave only eight valid CPDAGs in 1,344 matched searches. The remaining searches contained conflicting requests on at least one edge.

All 2,592 searches completed, with 3,720,343 CI calls. The table shows both methods at their selected thresholds on the expanded grid. Each pair lists KCI first and GCM second. Query counts, wall times and CPU times are medians per evaluation search. The memory column gives the maximum worker high-water mark in MiB.

| ω | Collider F1 | Queries | Wall seconds | CPU seconds | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .304 / .325 | 731.5 / 920 | 32.84 / 4.32 | 26.27 / 3.25 | 109 / 107 |
| 0.8 | .407 / .404 | 1,069 / 989.5 | 48.55 / 4.06 | 41.62 / 3.24 | 109 / 107 |
| 1.6 | .377 / .225 | 904.5 / 956.5 | 41.41 / 4.12 | 34.91 / 3.36 | 109 / 107 |

At ω = 1.6, raising GCM’s α increased the median query count from 474.5 to 956.5 and the median wall time from 3.08 to 4.12 seconds in this run. [Earlier measurements](../common-hsic/README.md#cost-and-scope) came from a different batch.

We selected thresholds by adjacency F1, including for the collider comparisons. F1 averages graphs. Counts pool edges. Search times include the marginal tests and conditional calls in the same worker and exclude creating the graph. Jobs ran on different nodes and under varying loads. Wall time, process CPU time and the worker's peak resident memory address different questions.

## What can transfer?

For an illustration, take a centered Gaussian parent with variance 2. Its covariance with sin(ωx) is 2ω exp(−ω²), by differentiating the Gaussian characteristic function. The cosine term has zero covariance by symmetry. At the three frequencies the values are .682, .844 and .247. This illustration concerns marginal covariance. Graph roots have variance 1, later parents can be non-Gaussian and adjustment can change the association. See [estimated residual covariance at ω = 1.6](../residual-signal/README.md).

The study varies one constant in one structural equation. Changing it can also change signal scale, marginal distributions and the queries asked. We chose the new frequencies and cutoffs after examining the original evaluation graphs. The pointwise intervals do not cover the choice of follow-up design. Neither interpolation between frequencies nor an optimum over all α follows from the six thresholds.

## Verification

The 432 searches shared with the earlier comparisons at ω = 1.6 reproduced all previous scores. Across their 246,357 ordered queries, the p-values agreed within 10⁻¹² and the resulting separating sets, skeletons and unshielded colliders agreed exactly. The checks used the [original KCI archive](../nonlinear-graphs/README.md) and the [shared marginal archive](../common-hsic/README.md). Replaying the new archive reproduces seven tables and one JSON record.

## Reproduction

[Replay the archived trials](../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) to verify the tables and figure. The [summary script](../../extension/frequency_summary.py) regenerates samples in the original node order, checks that marginal p-values agree across methods and independently reconstructs PC-Stable's ordered decisions. It compares the 432 overlapping searches with the earlier score table. The full cross-archive comparison of their p-values described above was a separate check.

For new measurements use the [fresh trial setup](../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run the first command for each index from 0 through 863. Run the second once after every task completes.

```bash
ci_trial extension.frequency "$work/frequency-raw" "$index"
# After all 864 tasks finish
ci_trial extension.frequency_summary "$work/frequency-raw" "$work/frequency" \
    --pack "$work/frequency.tar.gz"
```

[Execution counts and digests](summary.json) · [Archive checksum](SHA256SUMS) · [Generator](../../extension/frequency.py) · [Threshold selection](../../extension/frequency_scores.py)
