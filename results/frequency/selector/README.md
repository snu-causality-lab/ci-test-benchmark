# Can fixed queries choose among ten CI configurations?

[What if the test ignores Z?](../baseline/README.md) · [Choose by pilot F1](../pilot/README.md)

**The choice matched the highest observed mean adjacency F1 at both frequencies. Neither choice reached 80% reselection.** At ω = .4, the two leading settings differed by less than .001 in F1. At 1.6, substituting median KCI for empirical KCI cost .029. We knew the graph scores before adding the eight sets of missing queries. This is a retrospective comparison.

| ω | Choice on 24 training graphs | Chosen again | Mean F1 on 48 evaluation graphs | Shortfall from highest mean [95% interval] |
| ---: | --- | ---: | ---: | ---: |
| .4 | Balanced KCI | 69.7% | .8715 | 0 [.0000, .0068] |
| 1.6 | Empirical KCI | 66.4% | .8967 | 0 [.0000, .0364] |

The .01 margin held for both point estimates. At the higher frequency the interval extended well above .01. Median KCI was chosen in 29.4% and 33.4% of resamples, respectively. A switch in configuration costs little in the first comparison and more in the second.

**Does the choice transfer?** Holding the graph split fixed, training at .4 and evaluating at 1.6 gave F1 .8539, a shortfall of .0428 [.0222, .0569]. In the opposite direction F1 was .8084, a shortfall of .0631 [.0000, .0768]. The choice assumes access to labeled graphs that match the target mechanism. See also [transfer across fitted networks](../../networks/README.md).

The [monotone comparison](../monotone/README.md) applies the same rule at .05 to new training and evaluation graphs with hyperbolic tangent effects.

## What did the fixed questions miss?

Each training graph contributes equally to the mean balanced accuracy (BA). The evaluation columns show graph means for null rejection and recall on direct edges, both in percent, and adjacency F1 from PC-Stable. Per frequency, training uses 2,613 nulls and 693 direct edges and evaluation uses 5,141 nulls and 1,418 direct edges. The [pooled null rates](../settings/README.md) give equal weight to questions, so the rates differ slightly here.

| ω | Setting | Training BA (%) | Null rejection (%) | Edge recall (%) | Search F1 |
| ---: | --- | ---: | ---: | ---: | ---: |
| .4 | Balanced KCI | 94.84 | 4.65 | 96.51 | .8715 |
| .4 | GCM with CV | 93.85 | 4.73 | 93.50 | .8359 |
| .4 | Empirical KCI | 92.19 | 7.25 | 92.90 | .8084 |
| .4 | GCM .001 | 93.61 | 4.88 | 93.21 | .8244 |
| .4 | Median KCI | 94.71 | 4.66 | 96.89 | .8711 |
| .4 | GCM .0001 | 93.09 | 5.10 | 92.85 | .8146 |
| .4 | RCIT 25 | 92.02 | 5.17 | 89.46 | .6790 |
| .4 | RCIT 100 | 91.26 | 6.21 | 86.50 | .6738 |
| .4 | RCoT 25 | 93.08 | 5.53 | 92.45 | .7601 |
| .4 | RCoT 100 | 92.42 | 6.13 | 91.94 | .7528 |
| 1.6 | Balanced KCI | 94.04 | 8.67 | 96.01 | .8539 |
| 1.6 | GCM with CV | 77.79 | 5.29 | 63.22 | .5655 |
| 1.6 | Empirical KCI | 95.17 | 7.30 | 97.73 | .8967 |
| 1.6 | GCM .001 | 77.92 | 5.63 | 63.47 | .5608 |
| 1.6 | Median KCI | 94.98 | 4.94 | 95.27 | .8675 |
| 1.6 | GCM .0001 | 77.90 | 5.23 | 63.52 | .5629 |
| 1.6 | RCIT 25 | 88.55 | 5.81 | 82.82 | .5843 |
| 1.6 | RCIT 100 | 87.94 | 6.29 | 83.28 | .5773 |
| 1.6 | RCoT 25 | 92.52 | 5.72 | 89.22 | .6893 |
| 1.6 | RCoT 100 | 92.24 | 6.11 | 88.95 | .6860 |

**KCI bandwidth.** Median minus empirical KCI changed fixed edge recall by +3.99 percentage points [2.87, 5.23] at .4 and −2.46 [−3.59, −1.37] at 1.6. The differences have the same signs as the differences in adjacency F1. At 1.6 the gain in specificity almost offset the loss in recall under equal weighting. The two fixed balanced accuracies differed by −0.05 percentage points [−0.76, +0.67]. The [marginal control](../settings/marginal/README.md) compares the two methods on the subset that passed the initial HSIC screen.

**Feature count and regression.** At 1.6, RCoT with 25 features had higher fixed edge recall than GCM .001 (89.22% versus 63.47%) and higher search F1 (.6893 versus .5608). At .4 the two had similar fixed edge recall (92.45% and 93.21%), yet RCoT trailed by .064 in F1. The fixed questions provide no estimate of how often a search will encounter a difficult separator.

**Scope of the check.** The two choices above concern adjacency recovery. At 1.6 the selected empirical KCI rejected more than 5% of fixed nulls. Choosing by balanced accuracy allows excess rejection. The criterion also leaves out orientation errors and computational costs.

All 75,584 additional calls completed. We checked 3,338 direct-edge answers shared with the searches at .05 and compared 96 answers with direct backend calls or independent calculations. The four random feature settings recorded warnings on every call. The trial archive retains the warning categories for those settings. Peak memory is shared by the settings in each worker.

## How the choice works

For each of 24 training graphs, take the average of the fraction of correct nonrejections on fixed nulls and the fraction of rejections on fixed direct edges. Choose the configuration with the highest mean score, giving every training graph equal weight. Failed calls earn zero credit. The [query design](../../../docs/graph-queries-plan.md) uses the true graph and samples one conditioning set per direct edge. Edge recall measures detection on these questions. PC-Stable can remove an edge on any of several other questions, and it can remove it at the initial marginal test.

We evaluated mean adjacency F1 on 48 other graphs, using HSIC at order zero and the chosen test at orders one through three. Each sample contains 256 observations. We used the native .05 threshold in training and evaluation. The two frequencies share graphs and innovations. The [plan](../../../docs/graph-selector-plan.md) specifies the ten candidates, the tie order and the two descriptive checks. The earlier [three-candidate comparison](../queries/README.md) included Fisher Z and a third frequency. The results concern different candidate lists.

We resampled whole graphs 4,000 times within density and split. Each draw repeats selection on the training graphs and recomputes the highest evaluation mean. The intervals are pointwise bootstrap percentiles. The shortfall from the highest observed mean is nonnegative and can pile up at zero. That maximum is an optimistic reference. The results describe the stability of these choices on this simulation design. They do not account for choosing the configurations after seeing the earlier results.

[Selection](selection.csv) · [Transfer](transfer.csv) · [All candidates](candidates.csv) · [Paired differences](contrasts.csv) · [Graph counts](graphs.csv) · [Additional costs](costs.csv) · [Checks](summary.json) · [Trial checksum](SHA256SUMS)

## Reproduction

Use the [selection replay](../../../docs/reproduction.md#replay-the-ten-setting-selection) to reconstruct the tables. For new trials, use the [single-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run the first command for each index from 0 through 143. The second command uses the earlier releases in the replay directory.

```bash
ci_trial extension.graph_selector "$work/selector-raw" "$index"
archives="$PWD/.runs/selector-replay/archives"
ci_trial extension.graph_selector_summary "$work/selector-raw" "$work/selector" "$archives" \
    --pack "$work/selector.tar.gz"
```
