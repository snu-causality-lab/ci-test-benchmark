# When did pilot searches help?

**Four small-sample comparisons account for more than the entire average gain over the type-specific defaults.** At n = 100 and 250 on SANGIOVESE and MEHRA, pilot searches selected MXM MM over GFCM in both splits. On the other 41 comparisons, pilots averaged 0.51 and 0.58 adjacency F1 points below the defaults.

This breakdown is retrospective. We noticed these four differences in the observed results. Intervals treat the groups as fixed and do not account for picking them after inspection. Excluding HEALTHCARE as well as the four comparisons left differences of +0.34 [−0.37, +0.58] and +0.18 [−0.17, +0.84]. These results concern the fitted networks and the specified training procedures. They give no general sample-size threshold for choosing MXM MM.

## Results by sample size

Entries are **selection minus the type-specific comparator** in adjacency F1 points (0–100), with even draws used for training first, then odd draws. The comparator uses Fisher Z, stratified G² and GFCM. The two splits reuse the same 48 simulated draws. All methods in a cell face the same evaluation samples.

| Evaluation group | Cells | Pilot on peers | Queries on peers | Queries on target |
| --- | ---: | ---: | ---: | ---: |
| n = 100 | 9 | +5.11 / +4.39 | −0.07 / +0.63 | +5.67 / +0.97 |
| n = 250 | 9 | +4.55 / +4.31 | +0.08 / +0.90 | +1.31 / +2.34 |
| n = 500 | 9 | −0.24 / −0.61 | −2.01 / −2.81 | −0.80 / −1.30 |
| n = 1,000 | 9 | −1.60 / −1.29 | −2.21 / −2.15 | −2.85 / −2.46 |
| n = 2,000 | 9 | −1.10 / −0.82 | −1.27 / −1.38 | −2.56 / −1.22 |
| All | 45 | +1.34 / +1.20 | −1.10 / −0.96 | +0.15 / −0.33 |
| n ≥ 500 | 27 | −0.98 / −0.91 | −1.83 / −2.12 | −2.07 / −1.66 |
| Four comparisons above | 4 | +20.32 / +19.44 | +3.92 / +5.23 | +13.68 / +7.93 |
| Remaining comparisons | 41 | −0.51 / −0.58 | −1.59 / −1.57 | −1.17 / −1.14 |

Pilot gains over GFCM on SANGIOVESE were +18.46 / +16.10 at n = 100 and +9.95 / +9.28 at n = 250. On MEHRA the corresponding gains were +25.98 / +26.13 and +26.90 / +26.23. On the other 11 mixed comparisons, pilot selection averaged −3.00 / −2.76. [All 15 mixed comparisons and fixed tests](cells.csv)

## What changed on these mixed networks?

Both tests completed every search in these six cells except one MXM MM run on MEHRA. **The four gains coincide with higher recall.** On HEALTHCARE recall was almost unchanged. These figures combine both evaluation halves and use all 48 simulated draws. Adjacency F1 counts failures as zero. Recall averages successful searches only. The final column uses a separate fixed list of null queries and counts rejections among completed calls.

| Target | n | F1, GFCM → MXM MM | Recall, GFCM → MXM MM | Fixed Type I, GFCM → MXM MM |
| --- | ---: | ---: | ---: | ---: |
| SANGIOVESE | 100 | .405 → .578 | 25.6% → 41.1% | 7.3% → 6.2% |
| SANGIOVESE | 250 | .645 → .741 | 47.8% → 59.5% | 8.9% → 4.7% |
| MEHRA | 100 | .026 → .286 | 1.5% → 19.8% | 5.9% → 10.6% |
| MEHRA | 250 | .108 → .373 | 6.4% → 30.9% | 8.5% → 10.6% |
| HEALTHCARE | 100 | .571 → .557 | 41.0% → 41.2% | 8.9% → 11.2% |
| HEALTHCARE | 250 | .582 → .577 | 43.5% → 44.0% | 17.4% → 13.8% |

On MEHRA the gain in graph recovery coexisted with more than 10% null rejection for MXM MM at both small sample sizes. At n = 2,000 MXM MM completed only 18 of 48 searches. Its F1 was .741 on completed searches and .278 across all attempts. GFCM completed all 48 with F1 .670. Comparing only successful runs would change the ranking and the samples compared. [Counts, precision, recall and time by method](../methods.csv) · [One MXM failure mechanism](../README.md#a-resource-limit-in-mxm)

## What if the mixed comparator changes?

Only the mixed component of the comparator varies. The first two result columns average over all data types. The intervals are pointwise paired 95% bootstrap intervals for pilot minus comparator on the 27 larger-sample cells. The pilot's advantage over all five policies in the full average did not persist against GFCM or the basis function LRT at larger n.

| Mixed comparator | All 45 | n ≥ 500 | n ≥ 500, primary interval | n ≥ 500, reverse interval |
| --- | ---: | ---: | ---: | ---: |
| GFCM | +1.34 / +1.20 | −0.98 / −0.91 | [−1.83, −0.59] | [−1.44, −0.06] |
| MXM MM | +1.34 / +0.70 | +2.01 / +1.02 | [+0.85, +2.77] | [+0.25, +2.13] |
| FFCI | +3.39 / +2.89 | +2.52 / +1.76 | [+1.43, +3.27] | [+1.11, +2.79] |
| DG LRT | +1.87 / +1.85 | +1.12 / +1.08 | [+0.23, +1.57] | [+0.52, +2.02] |
| Basis function LRT | +1.29 / +1.09 | −0.32 / −0.62 | [−1.18, +0.10] | [−1.11, +0.27] |

[All contrasts and intervals](contrasts.csv) · [Each fixed policy minus the original policy](fixed.csv) · [Costs, training and ties](../README.md#test-selection-for-pc-stable-on-held-out-networks) · [Query resampling](../regret/README.md)

We resampled paired simulated draws 2,000 times, repeated selection, and kept the query lists fixed. Grouping changes only which evaluation cells enter the mean. The two peer networks used for training remain the same. The pilot used 10.5 times the total training worker time of peer queries in the primary split. The [shared time limit comparison](../budget-replay/README.md) uses different choices.

## Reproduction

Download the [paired scores](https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.5.0/network-scores-v2.5.0.csv.gz) and run from the repository root in the [recorded environment](../../../docs/reproduction.md#install-the-recorded-backends). The script verifies the scores and all 360 original choices, then reproduces six published overall differences and intervals before writing the tables. [Run record](summary.json)

```bash
python -m extension.network_by_size "$work/network-scores-v2.5.0.csv.gz" "$work/by-size"
for name in cells.csv fixed.csv contrasts.csv summary.json
do
    cmp "$work/by-size/$name" "results/networks/by-size/$name"
done
```
