# Mixed-data generator replay

The benchmark reruns the released GFCM and Popescu generators with their default evaluation seed ranges. A separate sawtooth experiment changes the nominal shift and continuous quadratic term independently. Its oracle CRT changes the null reference for the native FFCI and MRCIT statistics. [Frozen manifest](../../suites/mixed-replay.json) · [Data provenance](../../docs/data.md) · [Reproduction](../../docs/reproduction.md#replay-the-mixed-data-generators)

## Published generators

Nominal Type I error uses the methods' native p-values at `alpha = .05`. In the GFCM set, C denotes a continuous endpoint and K a categorical endpoint, in X, Y order. Every cell conditions on one continuous and one categorical variable.

| Generator and case | n | FFCI null rejects | MRCIT null rejects |
| --- | ---: | ---: | ---: |
| GFCM CC | 2,000 | 500/500 | 487/500 |
| GFCM CK | 2,000 | 500/500 | 122/500 |
| GFCM KC | 2,000 | 40/500 | 21/500 |
| GFCM KK | 2,000 | 28/500 | 24/500 |
| Popescu, three categorical levels | 1,000 | 3/100 | 4/100 |
| Popescu, four categorical levels | 1,000 | 3/100 | 6/100 |

The GFCM run covers the moderate sample size in §5.7. The Popescu run covers the two continuous endpoints in the Confounder notebook. Both use the benchmark's test panel. [GFCM §5.7](https://arxiv.org/html/2608.15332v1#S5.SS7) · [Popescu et al.](https://proceedings.mlr.press/v275/popescu25a.html)

FFCI returned zero on all 500 CC nulls and all 500 CC alternatives. Ranking its native p-values against an independent null reference rejected 0/500 in each split. In KC, the GFCM manuscript describes FFCI size of one for pairings with a continuous endpoint. At `n = 2,000` the released generator and FFCI adapter yielded 40/500 rejections, matching the benchmark's decision on every KC null. [GFCM §5.7](https://arxiv.org/html/2608.15332v1#S5.SS7) · [KC adapter cross-check](kc-published-adapter.json)

The [CC follow-up](gfcm-cc-ffci-rank/README.md) compares ranks of the FFCI raw statistic and native p-value on those same datasets, using the original independent reference split.

## Paired sawtooth comparison

Each cell uses the same 160 evaluation-null draws of the covariates and Gaussian innovations at `n = 1,000`. The category stays in the conditioning set in all four cells, including when its shift is zero.

| Nominal shift | Quadratic coefficient | FFCI null rejects | MRCIT null rejects |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 5/160 | 13/160 |
| .30 | 0 | 160/160 | 157/160 |
| 0 | .50 | 13/160 | 13/160 |
| .30 | .50 | 160/160 | 160/160 |

The shared nominal shift produces most of the observed increase in null rejection for these two configurations. With the quadratic term off, the increase was 96.9 percentage points for FFCI and 90.0 for MRCIT. GFCM and dense RBF × equality KCI gave 5/160 and 8/160 null rejections in the cell with both terms active. [Paired contrasts](paired-factorial.csv) · [Full panel](metrics.csv)

## Same-statistic oracle CRT

The final sawtooth cell has both terms active. Holding Y and Z fixed, the oracle draws 99 new X samples from the known conditional distribution for each dataset. Each draw goes through the same statistic calculation, including X-dependent preprocessing. MRCIT uses a fixed feature seed within a query. The oracle rank counts ties against rejection. [Conditional randomization test](https://doi.org/10.1111/rssb.12265) · [Capture and replay code](../../extension/replay_statistics.py)

| Statistic | Native null / alternative | Independent reference rank null / alternative | Oracle CRT null / alternative | Oracle Type I 95% Wilson interval |
| --- | ---: | ---: | ---: | ---: |
| FFCI | 160/160 · 80/80 | 0/160 · 0/80 | 10/160 · 80/80 | 3.4%–11.1% |
| MRCIT | 160/160 · 80/80 | 0/160 · 0/80 | 7/160 · 80/80 | 2.1%–8.8% |

This comparison uses knowledge of the true conditional distribution and concerns the specified sawtooth cell. It identifies how changing the reference distribution affects decisions for the same statistic. It leaves open how much residualization and individual approximation choices contribute to the native error.

## Tables and verification

- [Metrics](metrics.csv) include nominal size and power, achieved size and power from an independent null reference, and oracle CRT where run. Each row includes counts, Wilson intervals, all-attempt bounds, and observed median wall time. Read power alongside the corresponding size and completed call count. Conservative reference ranks can have low attained size when many native p-values tie at zero.
- [Paired sawtooth contrasts](paired-factorial.csv) include 95% paired bootstrap intervals for Type I error changes. Those intervals use 2,000 resamples of the replicate blocks.
- [Execution verification](verification.json) covers 6,360 dataset keys, 25,440 native calls, and 480 oracle CRT calls. Every call completed. The p-values from the 480 observed, instrumented runs exactly matched the native p-values. [Independent verification](factcheck.json) records source cross-checks, two full randomization replays, and independent recomputation of all 164 rejection-count rows.
- The wall times come from single-CPU affinity with parallelism across jobs. The replay timing uses reusable processes across multiple queries, may include initialization on the first call, and spans more than one GSDS node. The oracle times include data conversion and statistic capture on replacements. For controlled cold timings and worker memory, see the [typed resource profile](../typed-mixed/cost/README.md).

[Artifact checksums](checksums.sha256)
