# How do the parent function and search threshold affect PC-Stable?

**The ordering reverses when we change one coefficient inside the sine function.** With thresholds selected on training graphs, kernel ridge GCM had higher adjacency F1 at ω = 0.4. The interval included zero at 0.8. Empirical KCI had higher adjacency F1 at 1.6. Calling the model nonlinear is insufficient to choose between these tests.

The same 72 labeled graphs, edge weights and Gaussian innovations generate all three datasets per graph. A parent x contributes its weight times

$$
\sin(\omega x) + 0.7\left(\cos x - e^{-1/2}\right).
$$

The original study used ω = 1.6. Here we also use 0.4 and 0.8. The graphs have 20 nodes, n = 256 and a maximum conditioning order of three. Both searches use the same HSIC implementation for marginal queries. They differ in their conditional test, empirical causal-learn KCI or kernel ridge GCM with penalty .001.

[Design and limits](../../docs/frequency-plan.md) · [Individual searches](trials.csv) · [All thresholds and timings](fixed.csv) · [Selected thresholds](selection.csv) · [Paired comparisons](contrasts.csv)

## Choosing a threshold

We chose α separately for each test and frequency by mean adjacency F1 on 24 training graphs. We then evaluated both choices on the other 48 graphs. Intervals below are paired 95% percentile intervals over 4,000 bootstrap samples of graphs within each density, with training selection repeated. All three frequencies share graph IDs in every resample.

[![KCI minus GCM adjacency F1 and paired intervals at six thresholds and both training choices](adjacency.svg)](contrasts.csv)

| ω | Selected α, KCI / GCM | KCI F1 | GCM F1 | KCI minus GCM [95% interval] |
| ---: | ---: | ---: | ---: | ---: |
| 0.4 | .10 / .20 | .832 | .869 | −.037 [−.050, −.013] |
| 0.8 | .10 / .10 | .912 | .903 | +.009 [−.005, +.021] |
| 1.6 | .10 / .30 | .906 | .629 | +.277 [+.256, +.300] |

Both tests chose .10 at every frequency on the original grid of .01, .05 and .10. At that threshold the differences were −.029, +.009 and +.297. The reversal was already present. The expanded grid added .20, .30 and .50. All six selected thresholds are now interior. At ω = 1.6, the GCM choice of .30 repeated in 87.75% of training resamples. Relative to the original grid, the KCI advantage decreased by .020 (expanded minus original, −.020 [−.038, .000] with reselection).

At ω = 0.4 the choice can also change with the threshold itself. At a fixed .01, KCI led by .018 [.001, .035]. At .10, GCM led by .029 [.013, .044]. The intervals describe individual comparisons. We did not adjust them for searching across frequencies or thresholds.

**Why a change in α requires new searches.** Larger α makes a given p-value less likely to remove an edge. It can also leave more neighboring nodes available for subsequent conditioning sets. Every threshold therefore starts a fresh search. The largest thresholds probe graph recovery and have no interpretation as 5% CI tests.

At ω = 1.6, [GCM removed 694 true edges at order one](../residual-signal/README.md) when α was .10. Of these, **349** had a stopping p-value at or below .30. Only **108** of the 694 appeared in the final skeleton after rerunning with .30.

| New α | Original p ≤ new α | Same query reached | Same query reached and rejected CI | Survived order one | In final skeleton |
| ---: | ---: | ---: | ---: | ---: | ---: |
| .20 | 242 | 638 | 234 | 115 | 62 |
| .30 | 349 | 635 | 341 | 195 | 108 |
| .50 | 472 | 632 | 454 | 304 | 196 |

Across all pairs, moving from .10 to .30 added 151 true edges and removed three, for a net increase from 660 to 808. False positives rose from 129 to 367. Mean adjacency F1 rose from .609 to .629, while unshielded collider F1 fell from .251 to .225. This comparison includes changes outside the 694 original deletions.

[Same-edge counts](transitions.csv) · [Selection frequencies](frequencies.csv) · [Change in the paired contrast](changes.csv)

## Costs and collider decisions

All 2,592 searches completed, with 3,720,343 CI calls. The table shows both methods at their selected thresholds on the expanded grid. Each pair lists KCI first and GCM second. Query counts, wall times and CPU times are medians per evaluation search. The memory column gives the maximum worker high-water mark in MiB.

| ω | Collider F1 | Queries | Wall seconds | CPU seconds | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.4 | .304 / .325 | 731.5 / 920 | 32.84 / 4.32 | 26.27 / 3.25 | 109 / 107 |
| 0.8 | .407 / .404 | 1,069 / 989.5 | 48.55 / 4.06 | 41.62 / 3.24 | 109 / 107 |
| 1.6 | .377 / .225 | 904.5 / 956.5 | 41.41 / 4.12 | 34.91 / 3.36 | 109 / 107 |

At ω = 1.6, raising GCM’s α increased the median query count from 474.5 to 956.5 and the median wall time from 3.08 to 4.12 seconds in this run. [Earlier measurements](../common-hsic/README.md#cost-and-scope) came from a different batch.

We selected thresholds by adjacency F1, including for the collider comparisons. F1 averages graphs. Counts pool edges. Search times include the marginal tests and conditional calls in the same worker and exclude creating the graph. Jobs ran on different nodes and under varying loads. Wall time, process CPU time and the worker's peak resident memory address different questions.

## What can transfer?

For an illustration, take a centered Gaussian parent with variance 2. Its covariance with sin(ωx) is 2ω exp(−ω²), by differentiating the Gaussian characteristic function. The cosine term has zero covariance by symmetry. At the three frequencies the values are .682, .844 and .247. This illustration concerns marginal covariance. Graph roots have variance 1, later parents can be non-Gaussian and adjustment can change the association. See [estimated residual covariance at ω = 1.6](../residual-signal/README.md).

The study varies one constant in one structural equation. Changing it can also change signal scale, marginal distributions and the queries asked. We chose the new frequencies and cutoffs after examining the original evaluation graphs. The pointwise intervals do not cover the choice of follow-up design. Neither interpolation between frequencies nor an optimum over all α follows from the six thresholds.

## Verification

The 432 searches shared with the earlier comparisons at ω = 1.6 reproduced all previous scores. Across their 246,357 ordered queries, the p-values agreed within 10⁻¹² and the resulting separating sets, skeletons and unshielded colliders agreed exactly. The checks used the [original KCI archive](../nonlinear-graphs/README.md) and the [shared marginal archive](../common-hsic/README.md). Replaying the new archive reproduces seven tables and one JSON record.

## Reproduction

Use the [recorded Linux environment](../../docs/reproduction.md#install-the-recorded-backends). From the repository root set `work` to a fresh directory. The [replay](../../extension/frequency_summary.py) regenerates samples in the original node order, verifies digests, checks that marginal p-values agree across methods, and independently reconstructs PC-Stable's ordered decisions. Exact sample hashes can depend on the numerical platform.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
file=frequency-v2.9.0.tar.gz
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.9.0
curl -fL "$base/$file" -o "$work/$file"
(cd "$work" && sha256sum -c "$OLDPWD/results/frequency/SHA256SUMS")
python -m extension.frequency_summary "$work/$file" "$work/replay" --verify-dir results/frequency
```

For fresh measurements use indices 0 through 863, one allocated CPU per task. After all jobs complete run the second command once. The new timing and memory observations change the archive digest.

```bash
python -m extension.frequency "$work/raw" "$index"
python -m extension.frequency_summary "$work/raw" "$work/fresh" --pack "$work/fresh.tar.gz"
```

Rebuild the graph with `python -m extension.plot_frequency results/frequency/contrasts.csv "$work/adjacency.svg"`.

[Execution counts and digests](summary.json) · [Archive checksum](SHA256SUMS) · [Generator](../../extension/frequency.py) · [Threshold selection](../../extension/frequency_scores.py)
