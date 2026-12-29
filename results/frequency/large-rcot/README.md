# RCoT in PC-Stable at 1,024 observations

**Both RCoT settings improved adjacency F1 over stopping after HSIC at the same threshold.** Empirical KCI recovered more true edges at a much higher CPU cost. At α = .10, RCoT with 100 conditioning features reached .9405 F1 in 55 median CPU seconds per search. Empirical KCI reached .9679 in 2,110 seconds. The paired F1 difference, RCoT minus KCI, was −.0274 [−.0439, −.0109].

We reused the [48 evaluation graphs](../size/README.md) with 20 nodes, sine frequency ω = 1.6 and 1,418 true adjacencies in total. Each search started with the same 190 marginal HSIC tests on its graph. PC-Stable then tested conditioning sets of up to three variables. F1 gives each graph equal weight. Exact recovery requires every true adjacency and no false ones.

| α | Procedure | Mean F1 | True edges retained | False edges | Exact / 48 | Median CPU seconds |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| .05 | HSIC only | .6540 | 1,418 | 1,508 | 0 | — |
| .05 | RCoT 25 | .9195 | 1,215 | 31 | 3 | 47 |
| .05 | RCoT 100 | .9247 | 1,216 | 14 | 3 | 52 |
| .05 | Empirical KCI | .9794 | 1,391 | 33 | 18 | 1,943 |
| .05 | Kernel ridge GCM .001 | .7671 | 918 | 101 | 0 | 54 |
| .10 | HSIC only | .5994 | 1,418 | 1,888 | 0 | — |
| .10 | RCoT 25 | .9289 | 1,261 | 56 | 4 | 49 |
| .10 | RCoT 100 | .9405 | 1,265 | 21 | 5 | 55 |
| .10 | Empirical KCI | .9679 | 1,397 | 71 | 6 | 2,110 |
| .10 | Kernel ridge GCM .001 | .7782 | 966 | 142 | 0 | 66 |

## What changed with sample size?

The first 256 observations of each larger sample match the [earlier experiment](../baseline/search.csv). At α = .05, continuing after HSIC with RCoT reduced F1 at n = 256 and increased it at n = 1,024. At .10, both settings improved F1 at both sizes.

| α | Conditioning features | RCoT − HSIC at 256 | RCoT − HSIC at 1,024 [95% interval] |
| ---: | ---: | ---: | ---: |
| .05 | 25 | −.0649 | +.2654 [.2399, .2910] |
| .05 | 100 | −.0682 | +.2707 [.2453, .2961] |
| .10 | 25 | +.0623 | +.3295 [.3042, .3549] |
| .10 | 100 | +.0547 | +.3411 [.3149, .3674] |

**Here we used a common threshold.** A [separate training-graph comparison](selected/README.md) gives HSIC its own cutoff at n = 1,024. It reached .9459 when training could select numerical zeros alone and .9171 when restricted to the positive grid. [A direct calculation of the upper tail](tail/README.md) gave .9454 on a wider positive grid. The differences above measure the effect of continuing from the same initial screen. At n = 256, [allowing smaller HSIC thresholds](../baseline/lower/README.md) substantially improved the marginal baseline. The larger study covers one frequency and two settings of the [causal-learn Python RCoT port](../../../ci_benchmark/rcit.py). It does not evaluate RCIT at this sample size.

**Feature count.** At n = 1,024, 100 features left fewer false edges at both thresholds. The F1 differences for 25 minus 100 features were −.0053 [−.0210, +.0105] at .05 and −.0116 [−.0261, +.0029] at .10. Both simultaneous intervals include zero.

The intervals use 4,000 paired whole-graph resamples within density and the maximum absolute standardized deviation over all 20 F1 comparisons at n = 1,024. The [contrasts](contrasts.csv) also include pointwise percentile intervals. The samples are nested, and these intervals do not quantify the change across sample sizes.

## Costs and checks

All 192 RCoT searches completed. The logs counted 1,266,840 warnings across 158,355 conditional calls, eight per call on average. They record totals per search without warning categories. In a [separate check](../../../extension/rcot_warning_probe.py), we repeated the first conditional call of each order in each search. All 576 calls (342 distinct graph, setting and query combinations) reproduced the saved p-value within 1e−7 and the same decision. Each emitted eight `DeprecationWarning` messages. The check does not identify every warning in the original run. The [timings](comparison.csv) include marginal testing. HSIC alone reuses the recorded answers without a separate timer. Four RCoT searches shared each single-CPU worker, so peak memory is cumulative. KCI and GCM ran earlier in separate workers. Elapsed times are sensitive to node load.

The [replay](../../../extension/large_rcot_summary.py) reconstructed samples and search decisions, matched 36,480 RCoT marginal answers to the reference searches, checked 69,748 repeated conditional answers across thresholds and compared 24 answers with direct backend calls.

[Study plan](../../../docs/large-rcot-plan.md) · [Per-graph results](trials.csv) · [Checks](summary.json) · [RCoT archive checksum](../width-prediction/SHA256SUMS) · [Reference archive checksum](../../paired-grid/cv/SHA256SUMS) · [Reproduction instructions](../../../docs/reproduction.md#replay-the-three-graph-comparisons)
