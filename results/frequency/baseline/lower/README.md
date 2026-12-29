# Does empirical KCI improve on a stricter marginal screen?

**At ω = 1.6, the evidence for an adjacency F1 advantage disappeared when HSIC could choose smaller thresholds.** Mean F1 on 48 evaluation graphs rose from .8547 to .9032 for HSIC alone. PC-Stable with empirical KCI scored .9064. The paired difference was +.0032 [−.0185, +.0248]. The interval allows both a gain and a loss. It does not establish equivalence.

The [original comparison](../README.md) gave all procedures the same six thresholds. HSIC chose the smallest, .01, at every frequency. This exploratory analysis extends only the HSIC grid to 17 thresholds. It asks how sensitive the comparison is to the earlier lower limit.

[Apply the .0001 choice to 48 further graphs](../../width-prediction/transfer/README.md) from the same model.

## Results after choosing thresholds on training graphs

We used the same 24 training and 48 evaluation DAGs at each frequency, with 20 nodes and n = 256. Each procedure maximized mean training adjacency F1 separately at each frequency. Differences below subtract HSIC from PC-Stable and include simultaneous 95% intervals with selection repeated.

| ω | HSIC α / F1 | Empirical KCI α / F1 | KCI − HSIC | Kernel ridge GCM .001 α / F1 | GCM − HSIC |
| ---: | ---: | ---: | ---: | ---: | ---: |
| .4 | .01 / .775 | .10 / .832 | +.057 [.032, .083] | .20 / .869 | +.094 [.069, .119] |
| .8 | .0002 / .821 | .10 / .912 | +.091 [.066, .116] | .10 / .903 | +.082 [.055, .108] |
| 1.6 | .0001 / .903 | .10 / .906 | +.003 [−.019, .025] | .30 / .629 | −.274 [−.308, −.240] |

At .4 and .8, both PC-Stable procedures retained an advantage. At 1.6, the large KCI–GCM difference mainly reflects GCM's lower score relative to the stricter screen. It provides little evidence for choosing a conditional test over marginal screening for skeleton recovery in this setting.

**Holding α fixed answers a separate question.** At a common α, PC-Stable starts from exactly the pairs that HSIC retains and can only remove edges. At ω = 1.6, adding empirical KCI changed mean F1 by +.001 at α = .01 and +.230 at .10. Those [shared-threshold results](../search.csv) still hold. Here the selected procedures start from different screens.

## Why did the comparison change at ω = 1.6?

Lowering the HSIC threshold from .01 to .0001 removed 298 false edges and 114 true edges. At their selected thresholds, empirical KCI recovered 44 fewer true edges than HSIC and introduced 64 fewer false edges. Their similar mean F1 scores hide a precision–recall tradeoff.

| Procedure | α | True positives | False positives | Precision | Recall | Mean F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HSIC, original choice | .01 | 1,382 | 432 | .762 | .975 | .855 |
| HSIC | .0002 | 1,289 | 148 | .897 | .909 | .906 |
| HSIC, expanded choice | .0001 | 1,268 | 134 | .904 | .894 | .903 |
| HSIC | .00001 | 1,175 | 92 | .927 | .829 | .881 |
| Empirical KCI | .10 | 1,224 | 70 | .946 | .863 | .906 |
| GCM .001 | .30 | 808 | 367 | .688 | .570 | .629 |

Precision and recall pool counts over the 48 evaluation graphs, which contain 1,418 true edges. Mean F1 weights each graph equally.

## Selection stability and limits

The original threshold order was .05, .01, .10, .20, .30 and .50. For HSIC we appended .005, .002, .001, .0005, .0002, .0001, 10⁻⁵, 10⁻⁶, 10⁻⁸, 10⁻¹⁰ and 0. HSIC retains a pair when its recorded p-value is at most the threshold. The zero endpoint isolates 731 numerical zeros among 41,040 recorded answers. It has no interpretation as an exact probability of zero.

The first maximizer wins ties. No training maximum tied in the original samples or the 4,000 resamples. HSIC reselected its observed threshold in 95.50%, 74.25% and 45.05% of draws at ω = .4, .8 and 1.6. At 1.6, training F1 was .89993 at .0001 and .89981 at .0002. The latter won 34% of resamples. No draw chose a value below .0001 at that frequency. The small training difference gives little reason to prefer one exact cutoff.

We resampled whole graphs within density, independently for training and evaluation, sharing indices across procedures and frequencies. The intervals use the maximum absolute standardized bootstrap deviation across six paired differences. The [comparison table](search.csv) also gives pointwise intervals and a separate analysis holding the observed thresholds fixed. The earlier study adjusted across 142 comparisons. Neither adjustment accounts for choosing to expand the grid after seeing earlier results. This comparison depends on labeled training graphs and covers skeleton recovery alone.

## Reproduction

Follow the [graph replay instructions](../../../../docs/reproduction.md#replay-the-three-graph-comparisons). The [analysis](../../../../extension/hsic_lower.py) reads [frequency-v2.9.0.tar.gz](../../SHA256SUMS), checks the 1,296 earlier HSIC graph scores and reproduces the original choices and reselection counts. It makes no new CI calls.

[All thresholds and edge counts](thresholds.csv) · [Additional graph scores](graphs.csv) · [Original graph scores](../graphs.csv) · [Verification record](summary.json)
