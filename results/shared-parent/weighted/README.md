# Can weighted GCM detect a nonlinear direct effect?

**The result depended on the alternative.** The fixed-weight version of WGCM had 71.6% and 70.4% calibrated power for correlated innovations. For the two nonlinear direct effects, power was 43.2% and 38.8%. Neither direct-effect comparison with unweighted GCM resolved the ordering. Median KCI had higher power for both signs of the direct effect.

| Method | Native Type I (%) | Calibrated Type I (%) | ρ = +.20 | ρ = −.20 | β = +.55 | β = −.55 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| WGCM, fixed weights and GAM | 6.3 | 6.6 | 71.6 | 70.4 | 43.2 | 38.8 |
| GCM, kernel ridge .0001 | 6.0 | 5.8 | 87.6 | 84.0 | 45.4 | 36.6 |
| Median KCI | 7.1 | 5.6 | 78.0 | 66.8 | 83.8 | 81.4 |

The four power columns are percentages after independent null calibration. Calibration leaves sampling uncertainty. For WGCM, the 50th of 1,000 reference p-values was .054. Two reference values and one evaluation null equaled the cutoff. Strictly smaller values rejected 66 of 1,000 evaluation nulls [pointwise 95% bootstrap interval 4.6%, 9.4%]. The native rule p ≤ .05 rejected 63 [Wilson interval 5.0%, 8.0%]. [All native and calibrated rates](rates.csv)

## How large were the paired differences?

Each cell gives calibrated WGCM power minus the comparator in percentage points. Approximate simultaneous 95% percentile intervals adjust for these four comparisons. We resampled the independent reference and evaluation splits 2,000 times, keeping methods paired and recalculating each cutoff in every draw.

| Comparator | β = +.55 | β = −.55 |
| --- | ---: | ---: |
| GCM .0001 | −2.2 [−11.0, +7.5] | +2.2 [−6.8, +11.9] |
| Median KCI | −40.6 [−49.4, −30.9] | −42.6 [−50.7, −32.2] |

We chose the [question and comparators](../../../docs/weighted-parent-plan.md) after seeing the earlier [24 settings](../direct/README.md). The intervals do not adjust for that choice. All tests used the same 4,000 samples at n = 256, ω = 1.6 and three conditioning variables, including 500 per alternative. The correlation and direct effects differ in strength as well as form. [Paired decisions, counts and intervals](contrasts.csv)

**Which weighting scheme?** The [registered WGCM](../../../docs/ci-tests/wgcm.md) uses the authors’ R implementation with additive conditional means, seven sign weights per conditioning coordinate, a constant weight and 499 null simulations. The unweighted comparator uses kernel ridge regression. The comparison changes both the statistic and the regressions. In a [different design](../../../docs/methods.md#choose-a-ci-test) where dependence changes sign with Z, the same WGCM setting had much higher power than unweighted GCM. This study neither varies the number of weights nor tests WGCM inside PC-Stable.

## Resources and verification

All 4,000 WGCM calls finished, with no recorded Python warnings. On evaluation nulls, median process time was .206 seconds and median elapsed time was 8.78 seconds. The largest worker peak across all blocks was 331.34 MiB. Workers ran on one logical CPU and reused an embedded R session for 100 trials. Timing excludes initial R startup. Elapsed time varied with the shared compute environment. Peak memory covers the worker to date. Avoid comparing these times with isolated cold starts. [Costs](costs.csv)

The [analysis](../../../extension/weighted_parent_summary.py) matched all sample digests and reproduced 20 prior rejection counts and cutoffs. Six [direct R checks](../../../extension/weighted_check.py) matched both the adapter and the saved p-values. Use the [replay instructions](../../../docs/reproduction.md#replay-the-marginal-baselines-and-wgcm), [archive checksums](../../frequency/pilot/SHA256SUMS) and [input hashes](summary.json).
