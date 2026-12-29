# Which network nulls test adjustment for Z?

**Only 24 of 92 fixed null questions had an open path between the endpoints that conditioning on Z blocked.** On these questions, a permutation test ignoring Z rejected 3,127 of 5,760 times (54.3%). On the 44 other questions with nonempty Z, the endpoints were already d-separated marginally. The same control rejected 540 of 10,560 times (5.1%). The remaining 24 questions used no conditioning variables.

The distinction changes how to read the [original network results](../README.md). For example, DG-LRT on ALARM at n = 100 rejected 34/576 nulls (5.9%). Removing order zero left 18/384 (4.7%). **None** of those 384 calls involved endpoints that were marginally d-connected. ALARM provides no estimate for that subset. [Original counts by order](../strata.csv)

## Rejection rates when conditioning blocks a path

We kept every fixed question with nonempty Z whose endpoints were d-connected marginally and d-separated given Z in the full fitted DAG. The filter uses graph structure alone. **Order 1 / 2** counts distinct questions at each conditioning order. **Calls** gives the scheduled denominator per method across 48 draws at each of five sample sizes (100, 250, 500, 1,000 and 2,000). Test columns show percent rejected at nominal 5% among valid answers. A dash indicates no eligible questions.

| Continuous network | Order 1 / 2 | Calls | Ignore Z | Fisher Z | Linear GCM | RCoT | GFCM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ECOLI70 | 1 / 0 | 240 | 52.08 | 6.25 | 7.50 | 5.00 | 8.33 |
| MAGIC-NIAB | 0 / 0 | 0 | — | — | — | — | — |
| ARTH150 | 0 / 1 | 240 | 4.17 | 5.00 | 4.17 | 2.08 | 5.00 |

| Categorical network | Order 1 / 2 | Calls | Ignore Z | G² | DG-LRT | FFCI | GFCM | MXM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CHILD | 4 / 4 | 1,920 | 42.24 | 8.13 | 4.27 | 6.88 | 5.94 | 6.09 |
| ALARM | 0 / 0 | 0 | — | — | — | — | — | — |
| INSURANCE | 0 / 1 | 240 | 3.75 | 4.17 | 0.83 | 9.21 | 3.33 | 3.33 |

| Mixed network | Order 1 / 2 | Calls | Ignore Z | BF-LRT | DG-LRT | FFCI | GFCM | MXM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HEALTHCARE | 4 / 4 | 1,920 | 86.25 | 24.01 | 18.70 | 35.52 | 16.04 | 16.67 |
| SANGIOVESE | 0 / 4 | 960 | 52.71 | 3.75 | 4.27 | 15.00 | 9.27 | 5.52 |
| MEHRA | 0 / 1 | 240 | 4.17 | 4.58 | 5.00 | 0.00 | 2.08 | 4.17 |

Of 28,320 scheduled CI calls in this subset, 28,319 returned valid p-values. FFCI on INSURANCE returned 239 valid answers, with 22 rejections. The [24 questions](questions.csv) cover 22 distinct endpoint pairs. CHILD, HEALTHCARE and SANGIOVESE supply 20 questions. On ARTH150, INSURANCE and MEHRA the marginal control rarely rejected. An open path alone gives no guarantee of a large marginal association or adequate power to detect it.

## What the matched control tells us

At n = 2,000, DG-LRT on CHILD rejected 13/384 (3.4%) and the control rejected 256/384 (66.7%). The paired difference was −63.3 percentage points [95% interval −66.9, −59.4]. On HEALTHCARE, DG-LRT rejected 88/384 and the control rejected 380/384, a difference of −76.0 points [−80.2, −71.6]. Even after this reduction, **DG-LRT rejected 22.9% of true nulls on HEALTHCARE**.

The control tests marginal independence on the same endpoints and observations. Its rejections on marginally connected pairs can reflect genuine association. We used absolute centered cross-products for continuous pairs, G² for nominal pairs and between-group sums of squares for one nominal and one continuous endpoint. The p-value counts the observed statistic and ties or exceedances among 199 random permutations, divided by 200. A constant endpoint receives p = 1. We reused each marginal answer across methods and conditioning sets for that endpoint pair and draw. The comparison changes both the test and the variables used. It cannot isolate the effect of adding Z to a particular implementation.

**Uncertainty.** [Rates by sample size](rates.csv) give pointwise percentile intervals from 2,000 paired bootstrap resamples of the 48 whole datasets per network and sample size. We kept all questions on each draw together. Differences use CI minus control on valid pairs. Missing-call bounds assign all failures to either outcome. Blank intervals indicate no data, an empty resampled denominator or no variation in the bootstrap estimates. Intervals condition on the chosen models and questions. They do not cover the retrospective choice of comparisons or variation across new networks.

[Ranges by method](ranges.csv) give observed minima and maxima over network and sample-size combinations with valid answers. For categorical FFCI the range changed from 4.2–9.9% across all null questions to 2.1–16.7% after filtering. The latter maximum comes from 8 rejections in 48 draws of one INSURANCE question at n = 250. Use `all`, `nonempty`, `connected` and `separated` to compare the full set, all positive orders and the two marginal path groups. The pooled percentages above combine all five sizes.

## Reproduction

**Compact replay.** From the repository root, use the [recorded environment](../../../docs/reproduction.md#install-the-recorded-backends) and a fresh destination. The [replay script](../../../extension/replay-settings.sh) verifies the [release checksums](../../frequency/settings/SHA256SUMS), including `network-adjustment-v2.15.0.csv.gz`. It rebuilds the three CSV files and [run record](summary.json) from stored question labels, p-values and failure statuses, checks the original order counts, and compares the outputs byte for byte.

```bash
ci_python="$PWD/.runs/runtime/env/author-env/bin/python"
bash extension/replay-settings.sh "$ci_python" "$PWD/.runs/settings-replay"
```

**Original model and data checks.** Recomputing the path labels and permutation tests requires the directed models, original truth files, 840 archived trial shards and 2,160 exported datasets from the [external network study](../../../docs/reproduction.md#external-fitted-networks). The compact archive omits the models and observations. The [analysis](../../../extension/network_adjustment.py) verifies shard and dataset hashes, checks conditional d-separation and verifies marginal connectivity by shared ancestry. It reuses the original CI p-values. Fresh trials with different timings will fail the check against the [original shard hashes](../summary.json).

With those inputs under `$work`, run on one CPU with the recorded thread limits and fresh output paths.

```bash
python -m extension.network_adjustment "$work/truth" "$work/models" \
    "$work/shards" "$work/data" "$work/adjustment" \
    --pack "$work/network-adjustment-v2.15.0.csv.gz"
```
