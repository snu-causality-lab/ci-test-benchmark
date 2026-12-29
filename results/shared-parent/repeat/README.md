# Does the change in power ordering repeat on new samples?

**All four differences repeated in the predicted directions.** At a nominal 5%, native null rejection was 6.2% for kernel ridge GCM .0001 and 8.4% for median KCI. Independent null calibration gave 5.8% and 5.9%. The first two numeric columns show calibrated power in percent. Differences subtract KCI from GCM in percentage points.

| Alternative | GCM | KCI | Native difference | Calibrated difference [adjusted interval] |
| --- | ---: | ---: | ---: | ---: |
| Correlation +.20 | 88.4 | 80.2 | +4.0 | +8.2 [+2.0, +14.3] |
| Correlation −.20 | 83.6 | 65.2 | +11.8 | +18.4 [+8.8, +23.4] |
| Direct effect +.55 | 42.2 | 80.0 | −41.0 | −37.8 [−45.9, −30.8] |
| Direct effect −.55 | 36.6 | 82.0 | −48.8 | −45.4 [−54.0, −38.8] |

All [8,000 calls](costs.csv) completed without warnings. This comparison covers two previously selected settings under one common cause. Both strength and functional form change across alternatives. The result supports different orderings for these alternatives. It does not isolate their cause or predict PC-Stable performance.

![Paired differences for the original comparison and fresh samples](power.svg)

The [plot](../../../extension/plot_parent_repeat.py) reads both verified contrast tables. Run `python -m extension.plot_parent_repeat` from the repository root in a scratch copy without the output SVG.

## What was independent?

The [original direct-effect samples](../direct/README.md) shared the innovations from the correlation experiment used to choose the two settings. We fixed a [local protocol](../../../docs/parent-repeat-plan.md) before the new draws. The seed changed for the data, method keys and order. Each split has independent draws. Within a sign the two alternatives share the underlying Gaussian draws. Both settings receive identical inputs for every comparison.

There are 1,000 reference nulls per setting, 1,000 separate evaluation nulls and 500 evaluation samples for each alternative. Each observation has three conditioning variables. The frequency is 1.6 and n = 256. Rejection uses the 5% inclusive reference rank. Two thousand bootstrap draws resample each split separately, sharing indices across settings and paired alternatives. Each draw recomputes both reference cutoffs. Intervals for the four calibrated power differences use the .00625 and .99375 quantiles for approximate simultaneous 95% coverage. Native power and attained error remain descriptive.

## Reproduce the comparison

Use the [trial environment](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) and a fresh working directory. Run the [worker](../../../extension/parent_repeat.py) once per index from 0 through 39 on a single logical CPU each. Then run the [summary](../../../extension/parent_repeat_summary.py) once to pack and once to verify the same archive.

```bash
ci_trial extension.parent_repeat "$work/parent-raw" "$index"
# After all 40 blocks finish
ci_trial extension.parent_repeat_summary "$work/parent-raw" "$work/repeat" \
    --pack "$work/parent-repeat.tar.gz"
ci_trial extension.parent_repeat_summary "$work/parent-repeat.tar.gz" "$work/check" \
    --verify-dir "$work/repeat"
```

The original trial archive is on the compute cluster. The [record](summary.json) pins its hash and the analysis. For a new measurement, compare [rejection counts](rates.csv) and [paired differences](contrasts.csv). Resource measurements change across runs. The verifier reconstructs all samples and rechecks the first and last pair of method calls per split and mechanism.
