# Extending the paired sign comparison

This retrospective analysis adds four fixed methods to two linear cases in the
[sign experiment](../results/kci-controls/README.md). Earlier challenge and KCI
results motivated the comparison. The [schedule](../suites/sign-extension.json)
reuses those sign-experiment draws. It provides no independent replication.
The new results do not enter the original panels or grades.

## Design

Use 256 rows, 100 independent standard normal covariates and independent standard
normal innovations E and F. Set X = 0.6 Z₁ − 0.3 Z₂ + E and
Y = 0.3 Z₁ ± 0.5 Z₂ + ρ E + √(1 − ρ²) F. The plus sign gives near cancellation
of the shared causes in the marginal covariance (0.03 under the null). The minus
sign gives reinforcement (0.33). Keep X, Z, E, F and the method seed identical
across signs. Use separate draws for ρ = 0 and ρ = 3/√256, with 2,000 paired
replicates per split. Check the full data hashes against the original archive.

Run the registered OLS GCM, kernel ridge GCM, causal-learn RCoT and causal-learn
empirical-width KCI without tuning. Record native p-values, failures, warnings,
elapsed and CPU time and the worker's peak resident memory. Each method uses a
fresh worker per block on one CPU. Memory is a process high-water mark across
the block, including dependencies and both signs.

## Comparisons fixed for this extension

Report native rejection at p ≤ 0.05 under both the null and the alternative.
Read power alongside size. Give completed-call rates with 95% Wilson intervals,
scheduled counts and bounds assigning failures to rejection or nonrejection.
Withhold a contrast if any paired call is missing.

The main contrast is the change in kernel ridge GCM null rejection from
cancellation to reinforcement. Compare its pointwise 95% upper limit with
an increase of five percentage points. A limit below this margin addresses
increases only. Also report whether the entire interval lies between −5 and
+5 points. These descriptive margins concern this design alone.

For each split report reinforcement minus cancellation for each method,
kernel ridge minus OLS GCM under each sign, and the change in this GCM
difference. Report discordant counts for two-way comparisons. Use the original
2,000 paired bootstrap resamples within each split for percentile intervals,
without multiplicity adjustment. When all paired decisions coincide the
bootstrap interval collapses. Include the exact one-sided 95% upper bound
on the discordance probability in that case.

## Reproduction

Use the original environment with the package pins in the schedule and one
thread per numerical library. On Slurm, run each index from 0 to 99 once.
Keep standard output and logs outside the raw directory. Use a fresh output
directory for aggregation and the [original archive](../results/kci-controls/README.md)
for the second argument.

```sh
python -m extension.one_cpu -m extension.sign_extension RAW INDEX
python -m extension.sign_extension_summary RAW OLD_KCI_CONTROLS_RAW OUTPUT
```
