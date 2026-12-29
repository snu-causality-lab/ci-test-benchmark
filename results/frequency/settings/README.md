# Does lower null rejection predict better graph recovery?

[RCoT at n = 1,024](../large-rcot/README.md) · [Changing the bandwidth only on Z](../width-prediction/README.md) · [Extending the marginal threshold grid](../baseline/lower/README.md)

**The two bandwidth rules for causal-learn KCI give a counterexample.** At n = 256, median bandwidths gave native rejection closer to 5% than empirical bandwidths at both frequencies used in PC-Stable. Median bandwidths improved adjacency F1 at ω = 0.4 and reduced it at ω = 1.6. This comparison holds the implementation, regularization and Gamma reference fixed.

[CPDAG errors for all ten settings](orientation/README.md) · [Marginal HSIC on the same pairs](marginal/README.md) · [Direct edges and training on fixed queries](../selector/README.md)

## Rejection on identical null questions

The [48 evaluation DAGs](../nulls/README.md) determine 5,141 conditional nulls at each frequency. The 686 with a shared direct parent form a subset. Each entry is a percentage of p-values at or below .05, pooling questions across graphs. A graph with more questions has more weight here. We included the same number of observations, conditioning orders one through three and the same first nonempty separating sets for every test. The frequency changes the sine term in the structural equations.

| Setting | Fixed .4 | Fixed .8 | Fixed 1.6 | Common .4 | Common .8 | Common 1.6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KCI, empirical | 7.41 | 8.03 | 7.70 | 7.73 | 7.00 | 7.00 |
| KCI, median | 4.69 | 5.14 | 4.98 | 4.96 | 4.52 | 5.98 |
| KCI, balanced | 4.49 | 4.90 | 8.99 | 5.83 | 7.58 | 36.01 |
| GCM, .0001 | 5.06 | 4.92 | 5.08 | 4.81 | 4.66 | 5.54 |
| GCM, .001 | 4.80 | 4.75 | 5.60 | 5.10 | 4.23 | 10.93 |
| GCM, CV | 4.63 | 4.63 | 5.12 | 4.96 | 4.66 | 7.29 |
| RCIT, 25 | 5.10 | 5.33 | 5.76 | 5.69 | 5.25 | 7.58 |
| RCIT, 100 | 6.42 | 6.36 | 6.36 | 5.83 | 4.96 | 6.71 |
| RCoT, 25 | 5.56 | 5.58 | 5.74 | 3.64 | 3.94 | 7.43 |
| RCoT, 100 | 6.13 | 6.28 | 6.24 | 5.69 | 5.83 | 7.43 |
| Fisher Z | 6.91 | 8.99 | 13.79 | 19.24 | 31.92 | 72.59 |

For all questions at ω = 0.4 and 1.6, median minus empirical KCI was −2.72 and −2.72 percentage points, respectively. [Paired intervals](null_contrasts.csv) exclude zero at both frequencies. With a shared parent at 1.6, balanced KCI rejected 36.01%, compared with 5.98% for median KCI. These are separate implementations and differ in several settings.

[Rates and pointwise intervals](nulls.csv) · [Fixed counts per graph for the six additions](counts.csv) · [Earlier counts](../nulls/graphs.csv) · [Fixed query costs](costs.csv)

## Matched PC-Stable searches

Each F1 column gives mean adjacency F1 over the same 48 graphs. Each heading specifies frequency ω and threshold α. The timing columns give medians per search at ω = 1.6 and α = .10. The settings cover different batches and machine loads. CPU times include a variable number of CI calls. Elapsed times can differ considerably across batches.

| Setting | .4 at .05 | .4 at .10 | 1.6 at .05 | 1.6 at .10 | CPU (s) | Elapsed (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| KCI, empirical | .808 | .832 | .897 | .906 | 34.91 | 41.41 |
| KCI, median | .871 | .893 | .867 | .882 | 31.53 | 57.82 |
| KCI, balanced | .872 | .888 | .854 | .849 | 12.10 | 116.16 |
| GCM, .0001 | .815 | .854 | .563 | .608 | 1.91 | 7.98 |
| GCM, .001 | .824 | .861 | .561 | .609 | 2.25 | 3.08 |
| GCM, CV | .836 | .871 | .565 | .612 | 7.27 | 117.32 |
| RCIT, 25 | .679 | .736 | .584 | .634 | 6.98 | 36.58 |
| RCIT, 100 | .674 | .726 | .577 | .636 | 7.88 | 54.43 |
| RCoT, 25 | .760 | .813 | .689 | .739 | 8.23 | 40.99 |
| RCoT, 100 | .753 | .798 | .686 | .731 | 9.02 | 42.10 |

All searches use the same HSIC decisions at order zero, followed by the specified conditional test up to order three. For the 10 methods and settings here we compare two frequencies. The middle frequency and the Fisher Z baseline appear only in the fixed-query table on this page. See the [separate Fisher Z search](../fisher/README.md). Search comparisons target the skeleton. [Orienting a skeleton](../orientation/README.md) introduces other decisions.

### Which comparisons change?

* **KCI bandwidths.** At α = .10 the F1 difference for median minus empirical was +.060 [+.042, +.078] at ω = .4 and −.024 [−.042, −.006] at 1.6. The signs also held at .05. At the higher frequency and threshold .10, median KCI retained 1,159 true edges and added 68 false ones. Empirical KCI retained 1,224 true edges and added 70 false ones. Both the null and the alternative matter for skeleton recovery.
* **KCI versus GCM.** At .4 and α = .10, median KCI exceeded GCM with penalty .001 by .031 [.014, .048]. In the [earlier comparison](../balanced/README.md) empirical KCI trailed by .029 and balanced KCI led by .027. A change of bandwidth rule alone can reverse the ordering here.
* **Kernel ridge GCM.** The .0001 penalty had strong [calibrated power in both directions](../../shared-parent/README.md) for a single nonlinear common cause. At ω = .4, moving from .001 to .0001 lowered mean F1 by .010 at α = .05 and .007 at .10. At 1.6 both intervals included zero.
* **RCIT and RCoT.** We varied the number of conditioning features from 25 to 100, keeping the other maps at five features each. All eight simultaneous intervals for the F1 differences included zero. These intervals leave small differences unresolved. The [standalone comparisons](../../sensitivity/coverage.md) also cover 50 and 200 features.

[All F1 differences and graph win counts](search_contrasts.csv) · [Edge counts, collider F1, cost and warnings](search.csv) · [New searches](trials.csv) · [Verification](summary.json)

## Scope and uncertainty

We added the six settings after inspecting earlier results, including the standalone median KCI and GCM results. The [plan](../../../docs/graph-settings-plan.md) fixes five comparisons. We resampled whole graphs within density 4,000 times, sharing indices across settings. The approximate simultaneous 95% intervals use the maximum absolute standardized bootstrap deviation, separately for the 30 fixed-null differences and 20 adjacency F1 differences. The two frequencies use the same graphs. A comparison of two rules at two frequencies cannot validate a selector on a new network.

All 92,538 new fixed calls and 1,152 new searches completed on workers with one CPU and one numerical thread. Searches made 624,742 calls. The replay matched 218,880 marginal answers and 4,942 fixed-query overlaps within numerical tolerance and checked 108 fixed p-values against direct backend calls or a separate kernel ridge solve. All 61,692 fixed RCIT and RCoT calls recorded deprecation warnings. Search logs preserve total warning counts per search. Do not infer the cause of a search warning from the fixed calls.

## Reproduction

The [configuration replay](../../../docs/reproduction.md#replay-graph-settings-and-network-controls) checks the [release archives](SHA256SUMS). To make fresh trials, use the [one-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Run the first command once for each index from 0 to 143. Run the second command after all blocks finish, with the frequency and balanced graph archives from v2.9.0 and v2.12.0 in the archive directory.

```bash
ci_trial extension.graph_settings "$work/settings-raw" "$index"
archives="$PWD/.runs/settings-replay/archives"
ci_trial extension.graph_settings_summary "$work/settings-raw" "$work/settings" "$archives" \
    --pack "$work/settings.tar.gz"
```
