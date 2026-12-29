# Does cross-validation change GCM's performance in PC-Stable?

**At ω = 0.4, cross-validation improved GCM's mean adjacency F1 at both α = .05 and .10. Balanced KCI still led, and empirical KCI still trailed both GCM fits.** At ω = 1.6, empirical KCI led at both thresholds. Both KCI configurations outscored cross-validated GCM on all 48 graphs at each threshold.

Each F1 is a mean over graphs at n = 256. The last column reports the paired difference between cross-validated GCM and balanced KCI.

| ω | α | CV GCM | Fixed GCM | Balanced KCI | Empirical KCI | CV GCM minus balanced KCI [95% interval] |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .05 | .836 | .824 | .872 | .808 | −.036 [−.051, −.020] |
| 0.4 | .10 | .871 | .861 | .888 | .832 | −.017 [−.033, −.002] |
| 1.6 | .05 | .565 | .561 | .854 | .897 | −.288 [−.324, −.253] |
| 1.6 | .10 | .612 | .609 | .849 | .906 | −.237 [−.267, −.206] |

Relative to fixed GCM, the gains at ω = 0.4 were +.012 [+.003, +.020] at α = .05 and +.010 [+.003, +.017] at α = .10. At ω = 1.6, both intervals for this difference included zero. The [approximate simultaneous 95% intervals](contrasts.csv) cover all 12 comparisons of cross-validated GCM with the three alternatives. We used the maximum absolute standardized deviation across comparisons in 4,000 paired bootstrap resamples of whole graphs within density.

Balanced KCI's higher F1 at ω = 0.4 came with more false edges. At α = .05, cross-validated GCM retained 1,030 of 1,418 true adjacencies across the 48 graphs and added 27 false edges. Balanced KCI retained 101 more true edges and added 22 more false edges. At α = .10 the corresponding differences were 85 and 45. **Graph recovery alone cannot establish Type I error control.**

## Matched searches

Each comparison uses the same 48 evaluation DAGs with 20 nodes, 256 observations, and two choices of the [parent function](../README.md). Within a graph and frequency, every search sees the same data. At each threshold, all four procedures start with identical HSIC decisions and then use their own conditional tests through order three.

**Cross-validated GCM** selects kernel ridge penalties separately for the two endpoints on each conditional query. It uses the [five-fold prediction rule](../../paired-grid/cv/README.md), retains the median width and refits on the full sample. The same graph uses one fold assignment across queries, thresholds and frequencies. **Fixed GCM** uses .001 for both penalties. The [two KCI configurations](../balanced/README.md) use the empirical causal-learn width rule or the benchmark's balanced kernel with doubled Z width, ridge 1 and a Gamma reference.

We chose this comparison retrospectively after seeing the earlier KCI results. The estimates describe the specified structural equations and search settings. The [fixed conditional nulls](../nulls/README.md) address a separate question about rejection when conditional independence holds.

[Design](../../../docs/cv-graph-plan.md) · [Searches](trials.csv) · [Edge counts and costs](fixed.csv) · [Paired differences](contrasts.csv) · [Verification](summary.json)

## Cost and verification

At ω = 0.4 and α = .05, median CPU time per search was 7.44 seconds for cross-validated GCM, 2.47 for fixed GCM, 7.04 for balanced KCI and 17.61 for empirical KCI. Median elapsed times were 138.68, 3.24, 81.26 and 21.98 seconds, respectively. Machine load varied across batches, so elapsed times give a poor guide to relative computational cost. Peak worker memory for cross-validated GCM reached 126 MiB.

On one node, 24 of 192 first attempts (indices 72–95) reached the 28-minute Slurm limit. We reran only those tasks with identical code and seeds and longer scheduler limits. Timings cover completed attempts. All 192 searches finished without recorded warnings, making 104,190 test calls. The [replay](../../../extension/cv_graph_summary.py) reproduced scores for 576 previous searches, matched 36,480 marginal HSIC results and independently checked 20 conditional p-values by solving kernel ridge systems with an explicit intercept.

## Reproduction

Use the [one-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) in a fresh working directory. The summary checks the [v2.13.0 archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.13.0) and both earlier archives against their recorded digests. It compares all four output files byte for byte. [Release checksums](../nulls/SHA256SUMS)

```bash
mkdir -p "$work"
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
freq="$work/frequency-v2.9.0.tar.gz"
balanced="$work/balanced-graph-v2.12.0.tar.gz"
cv="$work/cv-graph-v2.13.0.tar.gz"
curl -fL "$base/v2.9.0/${freq##*/}" -o "$freq"
curl -fL "$base/v2.12.0/${balanced##*/}" -o "$balanced"
curl -fL "$base/v2.13.0/${cv##*/}" -o "$cv"
ci_trial extension.cv_graph_summary "$cv" "$work/cv-graph-replay" \
    --reference "$freq" --balanced-archive "$balanced" --verify-dir results/frequency/cv
```

For fresh trials, run the first command for each index from 0 through 191 and the second command once after all searches finish.

```bash
ci_trial extension.cv_graph "$work/cv-graph-raw" "$index"
ci_trial extension.cv_graph_summary "$work/cv-graph-raw" "$work/cv-graph-table" \
    --reference "$freq" --balanced-archive "$balanced" --pack "$work/cv-graph-fresh.tar.gz"
```
