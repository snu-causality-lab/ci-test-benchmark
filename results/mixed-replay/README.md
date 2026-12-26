# Mixed-data generator replay

These experiments measure CI calibration with continuous and nominal conditioning variables. The GFCM and Popescu runs use the released generators and their default evaluation seeds. The sawtooth design varies two sources of confounding on paired datasets. [Frozen manifest](../../suites/mixed-replay.json) · [Data provenance](../../docs/data.md) · [Reproduction](../../docs/reproduction.md#replay-the-mixed-data-generators)

## Published generators

The table reports null rejections with native p-values at nominal 5%. Each design conditions on one continuous and one categorical variable. In the GFCM rows, C denotes a continuous endpoint and K a categorical endpoint, in X, Y order. Popescu's Confounder design uses two continuous endpoints. [GFCM §5.7](https://arxiv.org/html/2608.15332v1#S5.SS7) · [Popescu et al.](https://proceedings.mlr.press/v275/popescu25a.html)

| Generator and case | n | FFCI null rejects | MRCIT null rejects |
| --- | ---: | ---: | ---: |
| GFCM CC | 2,000 | 500/500 | 487/500 |
| GFCM CK | 2,000 | 500/500 | 122/500 |
| GFCM KC | 2,000 | 40/500 | 21/500 |
| GFCM KK | 2,000 | 28/500 | 24/500 |
| Popescu, three-level conditioner | 1,000 | 3/100 | 4/100 |
| Popescu, four-level conditioner | 1,000 | 3/100 | 6/100 |

For GFCM CC, the [numerical analysis](gfcm-cc-ffci-rank/README.md) explains why FFCI returned zero on every query. The [regression and calibration comparison](gfcm-cc-ffci-factors/README.md) examines why the test still rejected every null after correcting the tail calculation.

In the KC replay, the released FFCI adapter matched all 500 benchmark decisions. The manuscript describes size one for pairings with a continuous endpoint. [GFCM §5.7](https://arxiv.org/html/2608.15332v1#S5.SS7) · [KC adapter cross-check](kc-published-adapter.json)

## Paired sawtooth comparison

The four settings share covariates and Gaussian innovations across 160 null replicates at `n = 1,000`. All four condition on the nominal variable, including when its shift is zero.

| Nominal shift | Quadratic coefficient | FFCI null rejects | MRCIT null rejects |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 5/160 | 13/160 |
| .30 | 0 | 160/160 | 157/160 |
| 0 | .50 | 13/160 | 13/160 |
| .30 | .50 | 160/160 | 160/160 |

The nominal shift accounts for most of the observed increase for FFCI and MRCIT. With both terms active, the GFCM and dense RBF × equality KCI controls rejected 5/160 and 8/160 nulls, respectively. [Paired contrasts and bootstrap intervals](paired-factorial.csv) · [Full panel](metrics.csv)

In a fresh replay with the quadratic term off, replacing FFCI's X feature regression with its known conditional mean reduced rejections on the shifted null from 160/160 to 10/160. Both versions rejected 80/80 shifted alternatives. [Known X feature means](sawtooth-known-x/README.md)

## Same-statistic oracle CRT

This comparison uses the sawtooth setting with both terms active. [Oracle procedure and statistic capture](../../docs/implementation.md#replay-statistic-capture)

| Statistic | Native null / alternative | Independent reference rank null / alternative | Oracle CRT null / alternative | Oracle Type I 95% Wilson interval |
| --- | ---: | ---: | ---: | ---: |
| FFCI | 160/160 · 80/80 | 0/160 · 0/80 | 10/160 · 80/80 | 3.4%–11.1% |
| MRCIT | 160/160 · 80/80 | 0/160 · 0/80 | 7/160 · 80/80 | 2.1%–8.8% |

The oracle results apply to this known-law sawtooth setting. How much residualization and individual approximation choices contribute to the native error remains open.

## Tables and verification

- [Metrics](metrics.csv) report rejection counts, Wilson intervals, all-attempt bounds, and median wall time. [Paired sawtooth contrasts](paired-factorial.csv) use 2,000 bootstrap resamples of the replicate blocks.
- [Execution verification](verification.json) covers 6,360 dataset keys, 25,440 native calls, and 480 oracle CRT calls. Every call completed, and all 480 instrumented observed p-values exactly matched the separate native calls. [Independent checks](factcheck.json) include two full randomization replays and recomputation of all 164 rejection-count rows.
- One logical CPU is used per call, with parallelism across jobs. Processes handle multiple queries, and jobs span several GSDS nodes. Oracle timings include conversion and statistic capture on replacements. [Controlled cold timing and memory](../typed-mixed/cost/README.md)

[Artifact checksums](checksums.sha256)
