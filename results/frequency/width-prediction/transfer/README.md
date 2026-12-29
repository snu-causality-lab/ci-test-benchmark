# Does the earlier HSIC threshold transfer to the new graphs?

The earlier training choice of .0001 gave mean adjacency F1 of .8970 on 48 new graphs. Both KCI procedures outperformed HSIC at a [shared threshold of .05](../README.md). With the smaller threshold for HSIC, the two differences were uncertain.

| Procedure | α | True adjacencies retained / 1,386 | False adjacencies | Mean F1 | Difference from HSIC [simultaneous 95% interval] |
| --- | ---: | ---: | ---: | ---: | ---: |
| HSIC only | .0001 | 1,209 | 109 | .8970 | Reference |
| Empirical KCI | .05 | 1,140 | 44 | .8940 | −.0031 [−.0207, +.0145] |
| KCI with median width on Z | .05 | 1,191 | 58 | .9083 | +.0113 [−.0067, +.0293] |

We added this analysis after seeing the results of the [width prediction](../README.md). HSIC uses the threshold selected on [24 earlier labeled training graphs](../../baseline/lower/README.md). We held this choice fixed and made no selection on the new graphs. The comparisons use different initial screens. They do not isolate the effect of conditional testing, and an interval spanning zero does not establish equivalence.

We resampled whole graphs 4,000 times in pairs within density. The intervals use the maximum absolute standardized deviation across the two differences. They condition on the original training choice. Edge counts pool graphs. F1 gives every graph equal weight.

The [replay](../../../../extension/width_screen.py) checks the earlier choice, reconstructs all 9,120 marginal decisions from the two saved searches per graph and verifies the original .05 scores. It makes no new test calls. See [graph scores](graphs.csv), [contrasts](contrasts.csv), [inputs and totals](summary.json) and [reproduction instructions](../../../../docs/reproduction.md#replay-the-three-graph-comparisons).
