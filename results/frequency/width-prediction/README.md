# Did the shared-parent results predict which KCI width would improve graph recovery?

**Yes, for this comparison.** Changing only the width of the conditioning kernel to the median rule raised mean adjacency F1 from .8940 to .9083 on 48 new DAGs. The paired increase was **+.0144 [+.0070, +.0216]**. Median on Z scored higher on 31 graphs, tied on seven and scored lower on ten.

We published the [prediction and decision rule in commit 00726d7](https://github.com/snu-causality-lab/ci-test-benchmark/blob/00726d718b46b577887b6d010b6ff9d060e17ea7/docs/width-prediction-plan.md) before collecting these data. The sole primary comparison required the lower endpoint of a two-sided 95% interval to exceed zero. The result supports the predicted direction. The interval still allows an increase smaller than .01.

## What changed in PC-Stable?

Each graph had 20 nodes and 256 observations from the [sine model](../../../docs/frequency-plan.md) at ω = 1.6. Both searches used the same marginal HSIC decisions at α = .05 and conditioned on at most three variables. Median on Z retained empirical widths for (X, 0.5Z) and Y. The [earlier ten settings](../settings/README.md) included a different configuration using median widths for all three kernels.

| Procedure at α = .05 | Mean adjacency F1 | True edges retained / 1,386 | False edges retained | F1 gain over HSIC [95% interval] |
| --- | ---: | ---: | ---: | ---: |
| HSIC alone | .7535 | 1,375 | 861 | — |
| Empirical KCI | .8940 | 1,140 | 44 | +.1405 [.1256, .1560] |
| KCI with median on Z | .9083 | 1,191 | 58 | +.1548 [.1385, .1718] |

Median on Z retained **51 more true edges and 14 more false edges** than empirical KCI. At order three it lost 28 true edges versus 69 for empirical KCI. The earlier decisions affect which edges and conditioning sets reach that order.

Counts pool edges across graphs. F1 gives each graph equal weight. We resampled whole graphs 4,000 times, keeping procedures paired and drawing 24 sparse and 24 dense graphs in each resample. The secondary HSIC comparisons use pointwise percentile intervals.

**The HSIC comparison here fixes α at .05.** On [other graphs with the same frequency](../baseline/lower/README.md), HSIC reached .9032 after training selected α = .0001. A [retrospective comparison](transfer/README.md) transferred that choice to these 48 new graphs. HSIC scored .8970. Both paired intervals against this stricter screen included zero.

## Scope and cost

We chose this prediction after seeing the [shared-parent results](../../shared-parent/direct/README.md) and earlier graph studies. In that standalone setting, median on Z had higher calibrated power for both signs of a direct effect and lower native null rejection (8.4% versus 14.5%). Both rates exceeded 5%. The graph searches used native p-values. One successful prediction on this mechanism provides limited evidence for selecting a CI test on other graphs, sample sizes or targets.

All 96 searches completed without recorded warnings. Median CPU time per search was 25.2 seconds for median on Z and 31.6 seconds for empirical KCI. Median wall times were 99.4 and 75.6 seconds, respectively, and depend on machine load. Each single-CPU worker ran both settings in a seeded order. Cumulative worker memory peaked at 130.4 MiB. HSIC alone reuses the marginal answers and has no separate timing.

The replay checked all 74,259 calls, including 18,240 marginal answers, and made 382 backend spot checks. The 48 labeled DAGs were distinct from each other and from all 144 earlier sine and tanh DAGs.

[Scores and costs](scores.csv) · [Paired differences](contrasts.csv) · [Individual graphs](trials.csv) · [Verification](summary.json) · [Plan](../../../docs/width-prediction-plan.md) · [Archive checksums](SHA256SUMS) · [Replay instructions](../../../docs/reproduction.md#replay-the-three-graph-comparisons)
