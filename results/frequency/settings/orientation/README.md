# Does the KCI bandwidth comparison hold after orientation?

**The reversal in [adjacency F1](../README.md) remains uncertain for CPDAG recovery.** At ω = .4 and α = .10, median KCI made fewer errors than empirical KCI under both tie rules. At ω = 1.6, empirical KCI had lower mean error, but all four intervals for that comparison included zero.

We replayed [ten PC-Stable settings](fixed.csv) on the same 48 evaluation DAGs with 20 nodes and n = 256. Structural Hamming distance (SHD) counts one error per unordered pair whose state differs from the generating graph’s completed partially directed acyclic graph (CPDAG). A missing or extra edge, a reversal and a directed versus undirected mismatch each cost one.

## Median KCI compared with two alternatives

Each entry gives the mean paired SHD difference and an approximate simultaneous 95% interval. **Negative values favor median KCI.** The two priorities select the smallest or largest observed node label when the [orientation rule](../../orientation/resolved/README.md) encounters a tie.

| Comparison | ω | α | Smallest first | Largest first |
| --- | ---: | ---: | ---: | ---: |
| Median − empirical KCI | .4 | .05 | −2.04 [−3.87, −0.21] | −1.77 [−3.66, +0.12] |
| Median − empirical KCI | .4 | .10 | −2.40 [−4.50, −0.29] | −3.10 [−4.93, −1.28] |
| Median − empirical KCI | 1.6 | .05 | +0.83 [−0.92, +2.59] | +1.02 [−1.15, +3.19] |
| Median − empirical KCI | 1.6 | .10 | +0.94 [−1.06, +2.94] | +0.77 [−1.05, +2.60] |
| Median KCI − GCM .001 | .4 | .05 | −1.83 [−3.32, −0.34] | −0.79 [−2.35, +0.76] |
| Median KCI − GCM .001 | .4 | .10 | −1.63 [−3.46, +0.21] | −1.52 [−3.32, +0.28] |
| Median KCI − GCM .001 | 1.6 | .05 | −7.31 [−9.19, −5.44] | −7.10 [−9.00, −5.21] |
| Median KCI − GCM .001 | 1.6 | .10 | −7.23 [−9.53, −4.93] | −6.71 [−9.19, −4.22] |

At ω = .4 and α = .10, median and balanced KCI both had higher adjacency F1 than GCM .001. The SHD intervals for both comparisons included zero under each priority.

At ω = 1.6, median KCI had lower SHD than GCM with either fixed penalty (.001 or .0001) under both priorities and thresholds. The gain came from recovering more of the skeleton. At α = .05 with the smallest label first, median KCI made 12.04 fewer adjacency errors and 4.73 more orientation errors per graph than GCM .001. Only edges present in both CPDAGs can incur orientation errors.

All simultaneous SHD intervals comparing the two GCM penalties or 25 versus 100 conditioning features within RCIT or RCoT included zero. The [paired comparisons](contrasts.csv) give the full intervals and graph win counts.

## Conflicts and uncertainty

Only 16 of 1,920 searches had compatible first-separator collider decisions. Both priorities preserved all 16. For the others, the rule kept the skeleton and repeatedly chose a sink that contradicted the fewest undecided triples at that step. With median KCI at ω = .4 and α = .10, collider decisions requested opposite directions on 22.08 edges per graph. The smallest-first rule dropped 36.83 collider requests and added 0.33 per graph. Changing priority changed the CPDAG in 1,809 of 1,920 searches. The results depend on how conflicts are resolved.

We resampled whole graphs within density 4,000 times, sharing draws across all settings. The intervals above use the maximum absolute standardized bootstrap deviation across eight method pairs, two frequencies, two thresholds and two priorities. The CSV also gives pointwise percentile intervals. This retrospective extension uses the [earlier rule](../../../../docs/resolved-orientation-plan.md) with a different set of 64 comparisons. The intervals account for those comparisons alone.

## Reproduction

The [replay instructions](../../../../docs/reproduction.md#replay-the-alternative-mechanisms) cover the six [pinned archives](summary.json). The [analysis](../../../../extension/settings_orientation.py) made no new CI calls. It verified all 3,840 CPDAGs, matched the [1,536 earlier rows at n = 256](../../orientation/resolved/trials.csv) and saved [2,304 rows for the six additional settings](trials.csv).
