# What does PC-Stable gain after marginal screening?

**HSIC reached .903 at ω = 1.6 when allowed to choose smaller thresholds.** Empirical KCI’s advantage was uncertain at +.003 [−.019, +.025]. See the [extended threshold comparison](lower/README.md) before interpreting the original grid.

**On the original six thresholds**, stopping after HSIC achieved mean adjacency F1 of .855 at ω = 1.6. When each procedure chose its own threshold, empirical KCI reached .906 and kernel ridge GCM reached .629. At ω = .4 and .8, both conditional procedures improved on the marginal baseline.

HSIC alone keeps every pair with marginal p ≤ α. PC-Stable starts with those same edges at a shared α and can remove more at conditioning orders one through three. The [frequency study](../README.md) uses 20 nodes and n = 256. The same DAGs, weights and innovations appear at all three frequencies.

## When each procedure chooses α on the original grid

We maximized mean adjacency F1 on 24 labeled training DAGs separately for each procedure and frequency. Ties go to the first threshold in the original order (.05, .01, .10, .20, .30, .50). HSIC chose .01, the smallest value tried, at every frequency and in all 4,000 resamples. The table shows means on the other 48 graphs and paired F1 differences from HSIC with simultaneous 95% intervals.

| ω | HSIC F1 | Empirical KCI α / F1 | KCI − HSIC | GCM .001 α / F1 | GCM − HSIC |
| ---: | ---: | ---: | ---: | ---: | ---: |
| .4 | .775 | .10 / .832 | +.057 [.028, .087] | .20 / .869 | +.094 [.066, .123] |
| .8 | .778 | .10 / .912 | +.134 [.104, .164] | .10 / .903 | +.125 [.091, .159] |
| 1.6 | .855 | .10 / .906 | +.052 [.025, .078] | .30 / .629 | −.225 [−.267, −.183] |

**A shared threshold answers a different question.** At ω = 1.6, continuing with empirical KCI after the same HSIC pass changed F1 by +.001 [−.025, .026] at α = .01, +.143 [.116, .169] at .05 and +.230 [.206, .254] at .10. Comparing independently chosen thresholds also allows the initial screens to differ.

## Which settings fell below HSIC?

Only the two original conditional procedures have training searches at all six thresholds. For the [ten settings](../settings/README.md) we compare fixed PC-Stable thresholds against HSIC at its training choice of .01. Each cell shows mean evaluation F1. In the ten PC-Stable rows, **↑ and ↓** mark simultaneous intervals for the difference from that selected baseline entirely above or below zero. Unmarked differences remain uncertain.

| Procedure | ω = .4, α = .05 | .4, .10 | 1.6, .05 | 1.6, .10 |
| --- | ---: | ---: | ---: | ---: |
| HSIC at selected α = .01 | **.775** | **.775** | **.855** | **.855** |
| HSIC at column α | .739 | .680 | .754 | .677 |
| Empirical KCI | .808 ↑ | .832 ↑ | .897 ↑ | .906 ↑ |
| Median KCI | .871 ↑ | .893 ↑ | .867 | .882 |
| Balanced KCI | .872 ↑ | .888 ↑ | .854 | .849 |
| GCM .0001 | .815 ↑ | .854 ↑ | .563 ↓ | .608 ↓ |
| GCM .001 | .824 ↑ | .861 ↑ | .561 ↓ | .609 ↓ |
| GCM with cross-validation | .836 ↑ | .871 ↑ | .565 ↓ | .612 ↓ |
| RCIT 25 | .679 ↓ | .736 ↓ | .584 ↓ | .634 ↓ |
| RCIT 100 | .674 ↓ | .726 ↓ | .577 ↓ | .636 ↓ |
| RCoT 25 | .760 | .813 ↑ | .689 ↓ | .739 ↓ |
| RCoT 100 | .753 | .798 | .686 ↓ | .731 ↓ |

At ω = 1.6 and α = .05, the three kernel ridge GCM settings and both feature counts for each of RCIT and RCoT also fell below HSIC at the **same** α. At .10 both RCoT settings improved on the shared screen but fell below HSIC at .01. At ω = .4, both RCIT settings showed the same pattern at .10.

At ω = 1.6, only empirical KCI cleared a .01 improvement over selected HSIC by the simultaneous lower bound. Median KCI gained .0128 [−.0143, .0399] at .05 and .0272 [−.0007, .0552] at .10. Its pointwise interval at .10 was [.0115, .0431].

## Can a procedure that ignores Z score well on fixed questions?

Yes. We applied the marginal p-value to each [fixed question](../selector/README.md) at α = .05, ignoring its conditioning set Z. Each graph contributes equally. Balanced accuracy averages the fraction of conditional nulls retained and the fraction of direct edges detected. We kept this control outside the original selection.

| ω | Training balanced accuracy | Evaluation null rejection | Evaluation direct-edge detection | Evaluation balanced accuracy |
| ---: | ---: | ---: | ---: | ---: |
| .4 | .8793 | 10.81% | 86.69% | .8794 |
| .8 | .8666 | 24.13% | 97.79% | .8683 |
| 1.6 | .9248 | 14.59% | 98.61% | .9201 |

At 1.6, HSIC scored above the tested GCM, RCIT and RCoT configurations on evaluation balanced accuracy. The simultaneous intervals excluded zero against GCM and RCIT and included zero against RCoT. All three KCI scores were higher (.9367–.9522). At .4 all ten conditional settings scored above HSIC, including both RCIT settings whose searches lost F1.

The null pairs have [open paths before conditioning](../settings/marginal/README.md). Their rejection rate measures errors against the conditional labels. It cannot assess the size of a marginal test under marginal independence. Each direct edge receives just one fixed conditioning set. High balanced accuracy alone establishes neither adequate adjustment nor successful recovery through repeated adaptive queries.

## Uncertainty and reproduction

We resampled whole graphs within density, independently for training and evaluation, sharing graph indices across procedures, thresholds and frequencies. We repeated threshold selection in each draw where applicable. Approximate simultaneous 95% intervals use the maximum absolute standardized bootstrap deviation separately across 142 F1 differences and 132 fixed-query differences. The [search table](search.csv) also reports pointwise percentile intervals with the observed choices locked and with selection repeated. This retrospective analysis measures skeleton recovery on one mechanism and requires labeled training graphs for tuning.

The [replay instructions](../../../docs/reproduction.md#replay-the-marginal-baselines-and-wgcm) use [frequency-v2.9.0.tar.gz](../SHA256SUMS) and the [pinned input tables](summary.json). The [analysis](../../../extension/hsic_baseline.py) verified 190 marginal answers per dataset across 2,592 original searches, covering 216 datasets and 41,040 distinct pair evaluations. It used no new CI calls.

[Per-graph counts and F1](graphs.csv) · [Threshold choices](thresholds.csv) · [All search differences](search.csv) · [Fixed-query rates and differences](queries.csv)
