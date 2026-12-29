# Can fixed queries choose a CI test on new graphs with monotone effects?

[What did conditional tests add after HSIC?](screen/README.md) · [Choose by pilot F1](../pilot/README.md)

**The rule chose median KCI in both comparisons. Its mean adjacency F1 of .9323 fell just outside the planned .01 margin in each.** Both 95% intervals for the shortfall span .01. Frequent reselection did not guarantee the highest F1.

| Candidate set | Median KCI chosen again | Highest observed mean F1 | Shortfall [95% interval] |
| --- | ---: | --- | ---: |
| All ten settings | 85.0% | GCM with cross-validation, .9453 | .0131 [.0018, .0242] |
| Empirical KCI, median KCI and GCM .0001 | 99.05% | GCM .0001, .9431 | .0109 [.0051, .0166] |

The [plan](../../../docs/monotone-plan.md) fixed both comparisons before these runs. We drew 72 new 20-node DAGs, with 256 observations each, signed additive tanh effects and independent Gaussian noise. Both the graph draws and the mechanism changed from the [sine study](../selector/README.md). The comparison cannot isolate their individual contributions.

## Fixed questions and graph search

On 24 training graphs, each setting answered 2,618 fixed null questions and 691 questions about direct edges. Balanced accuracy (BA) gives specificity and edge recall equal weight. On 48 separate graphs, PC-Stable used the same marginal HSIC, α = .05 and conditioning sets of up to three variables. Rates and F1 give each graph equal weight.

| Setting | Training null rejection (%) | Training edge recall (%) | Training BA (%) | Evaluation F1 | Median CPU seconds per search |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balanced KCI | 4.68 | 98.27 | 96.79 | .9230 | 8.65 |
| GCM with cross-validation | 5.40 | 98.76 | 96.68 | **.9453** | 10.50 |
| Empirical KCI | 7.43 | 96.71 | 94.64 | .8889 | 30.27 |
| GCM .001 | 5.33 | 98.76 | 96.72 | .9425 | 2.92 |
| Median KCI | 4.76 | 98.89 | **97.06** | .9323 | 34.85 |
| GCM .0001 | 5.61 | 98.76 | 96.57 | .9431 | 2.87 |
| RCIT 25 | 5.26 | 96.59 | 95.66 | .8260 | 9.64 |
| RCIT 100 | 6.57 | 96.53 | 94.98 | .8121 | 10.84 |
| RCoT 25 | 5.04 | 97.93 | 96.45 | .8733 | 9.99 |
| RCoT 100 | 5.86 | 98.05 | 96.10 | .8599 | 12.19 |

Median KCI had slightly higher training edge recall than cross-validated GCM. During search it retained 1,228 of 1,390 true edges and added 34 false edges. Cross-validated GCM retained 1,247 and added 19. Search can remove a true edge after any one nonrejection, while training asks one fixed question per direct edge. For a lower CPU budget, both fixed GCM penalties reached .94 F1 here with a median below three CPU seconds per search.

We resampled whole graphs 4,000 times within density and split, keeping settings paired. Each draw repeated training selection and recomputed the best evaluation mean within the candidate set. The intervals are pointwise bootstrap percentiles. The observed maximum is optimistic, and the two comparisons use the same observations.

[Selection](selection.csv) · [Candidates and uncertainty](candidates.csv) · [Paired differences](contrasts.csv) · [Training graphs](training.csv) · [Evaluation searches](trials.csv) · [Training cost](costs.csv) · [Search cost and edge counts](search.csv)

## Reproduction

All 72 blocks completed, covering 33,090 training calls and 480 searches. The [checks](summary.json) include replay of 413,955 search calls, agreement across settings on 91,200 marginal calls and 119 numerical spot checks. RCIT and RCoT produced warnings in both splits. Wall time includes long file system waits on some nodes. Peak memory is cumulative within each graph worker.

Use the [release replay](../../../docs/reproduction.md#replay-the-alternative-mechanisms) and the [checksum](SHA256SUMS) for `monotone-graph-v2.17.0.tar.gz`. For fresh trials use the [single-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and run the first command for each index from 0 through 71. Run the second once all blocks finish.

```bash
ci_trial extension.monotone_graph "$work/monotone-raw" "$index"
ci_trial extension.monotone_summary "$work/monotone-raw" "$work/monotone" \
    --pack "$work/monotone.tar.gz"
```
