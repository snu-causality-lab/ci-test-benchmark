# Comparing conditional tests after the same marginal decisions

At a common α the two searches have the same HSIC p-values and start conditional testing with the same edges. At ω = 1.6, empirical KCI recovered a better skeleton by adjacency F1 on **all 48 graphs at each of the six thresholds**. At ω = 0.4, kernel ridge GCM led on average at .10 and .20 with intervals excluding zero. At .05 the direction was uncertain.

The entries give mean adjacency F1 for KCI minus GCM with approximate simultaneous 95% bootstrap intervals across the 18 cells. Each column uses the same 48 evaluation graphs. Positive differences favor KCI.

| Shared α | ω = 0.4 | ω = 0.8 | ω = 1.6 |
| ---: | ---: | ---: | ---: |
| .01 | +.018 [−.006, +.043] | +.033 [+.012, +.054] | +.400 [+.361, +.440] |
| .05 | −.016 [−.041, +.010] | +.018 [−.001, +.037] | +.336 [+.298, +.374] |
| .10 | −.029 [−.051, −.007] | +.009 [−.009, +.027] | +.297 [+.264, +.330] |
| .20 | −.025 [−.046, −.004] | +.010 [−.011, +.031] | +.264 [+.230, +.297] |
| .30 | −.017 [−.038, +.003] | +.001 [−.021, +.024] | +.245 [+.216, +.273] |
| .50 | +.015 [−.003, +.033] | +.002 [−.017, +.022] | +.226 [+.195, +.257] |

[Counts, graph wins, ties and losses](contrasts.csv) · [Selected thresholds and pointwise intervals](../README.md) · [Individual trials](../trials.csv)

**How the intervals were calculated.** In each of 4,000 resamples we drew whole graphs within density, keeping graph indices common across all cells and both tests. We divided each centered bootstrap difference by its bootstrap standard deviation and took the largest absolute value across the 18 cells in that draw. The 95th percentile of these maxima multiplies each standard deviation to form the half-width. This exploratory calculation covers only these fixed contrasts. The choice of equations, methods and frequencies followed earlier results. The intervals do not cover that selection.

**Interpretation.** The same α does not imply the same conditional Type I error or the same later queries. The counts of true edges removed at the marginal step are identical within each cell. The [archive replay](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches) checks agreement of the marginal p-values. To reproduce this table from the checked trials, run the [paired analysis](../../../extension/fixed_alpha.py) from the repository root.

```bash
set -eo pipefail
python -m extension.fixed_alpha | cmp - results/frequency/shared-alpha/contrasts.csv
```
