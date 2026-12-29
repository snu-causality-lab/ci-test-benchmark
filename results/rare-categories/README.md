# What changes when a category in Z becomes rare?

**Failures increased for the analytic MixCIT reference at both sample sizes.** With n = 160, it returned 201 answers on 500 null samples with rare categories. A rate of 20/201 among completed calls leaves 299 decisions unresolved. Depending on how a user handles failures, the rejection rate over scheduled calls can range from 4.0% to 63.8%. Five other settings completed every call.

| MixCIT §4.2 | n | Failed under uniform | Failed under rare | Paired increase in failure rate, percentage points [simultaneous 95% limits] |
| --- | ---: | ---: | ---: | ---: |
| Null | 160 | 12/500 | 299/500 | +57.4 [46.1, 66.6] |
| Null | 256 | 13/500 | 178/500 | +33.0 [22.4, 42.4] |
| Alternative | 160 | 3/300 | 177/300 | +58.0 [44.2, 68.3] |
| Alternative | 256 | 17/300 | 89/300 | +24.0 [9.4, 37.1] |

Of [788 failures](rates.csv), 638 occurred when a category present in the sample had fewer than four rows. The [local fit](../../ci_benchmark/mixcit.py) needs three other observations for two continuous coordinates and an intercept. The remaining 150 involved a nonpositive or numerically zero overlap variance. These findings concern the registered [analytic reference](../../docs/ci-tests/mixcit.md).

## Native rejection at 5%

Each entry gives a percentage, from uniform to rare. Ranges for MixCIT account for every unresolved decision. Read power alongside null rejection. For example, GFCM rejected 91.7% of rare-category alternatives at n = 256 and 8.8% of nulls. The [simultaneous outer limits](contrasts.csv) for changes in rejection include zero in all 24 comparisons, so these data leave the direction of each population change uncertain.

| Setting | Null, n = 160 | Power, n = 160 | Null, n = 256 | Power, n = 256 |
| --- | ---: | ---: | ---: | ---: |
| DG LRT | 3.6 → 4.0 | 6.0 → 7.3 | 5.0 → 5.4 | 4.3 → 6.7 |
| Basis LRT | 2.4 → 2.4 | 26.0 → 25.3 | 3.4 → 3.4 | 42.0 → 38.0 |
| FFCI | 5.0 → 3.8 | 25.3 → 19.3 | 5.8 → 5.4 | 62.7 → 50.3 |
| GFCM | 6.8 → 8.6 | 74.0 → 67.7 | 8.2 → 8.8 | 93.7 → 91.7 |
| RBF × equality KCI | 7.4 → 4.6 | 28.3 → 22.7 | 8.0 → 5.8 | 39.7 → 39.0 |
| Analytic MixCIT | 16.6–19.0 → 4.0–63.8 | 35.0–36.0 → 12.3–71.3 | 14.4–17.0 → 8.2–43.8 | 41.3–47.0 → 28.7–58.3 |

## What the comparison changes

The [first comparison](../typed-mixed/accuracy/README.md#continuous-and-nominal-endpoints) changed n and the probability of each category together. We kept the same conditional equations for continuous X, nominal Y and two covariates. We changed the distribution of the nominal covariate from uniform to (.90, .08, .02) at both sample sizes. Each pair shares the continuous covariate, category uniforms, X innovations and Y uniforms. The smaller sample uses the first 160 observations. Reweighting the categories also changes the marginal distributions of the endpoints.

The [design](../../docs/rare-categories-plan.md) uses independent draws for the null and quadratic alternative of strength .8. It uses 500 null and 300 alternative replicates per condition. We chose six settings after inspecting the earlier results. This study asks how the native tests behave when users have no matched reference samples.

For each test, count rejections at 5% over all scheduled calls. The lower bound sets all failed calls to nonrejection and the upper sets them to rejection. The smallest possible increase subtracts the uniform upper bound from the rare lower bound. Reverse the roles of the bounds for the largest increase. These bounds describe missing decisions in the sample. They have no confidence level.

The [paired contrasts](contrasts.csv) include simultaneous uncertainty. At each endpoint the difference equals the probability of rejection only under rare categories minus the probability only under uniform categories. We subtract opposing exact Clopper–Pearson limits for these probabilities. The same construction covers failure differences. Bonferroni correction spans 24 comparisons × 3 contrasts × 2 probabilities. Read `lower_lo` and `upper_hi` together for the outer limits. This conservative construction covers all contrasts simultaneously at least 95% of the time under independent simulation replicates and permits arbitrary dependence within each replicate.

## Reproduce

Install the [GFCM and Tetrad backends](../../docs/reproduction.md#run-the-gfcm-and-ffci-comparison) and use the [single-CPU launcher](../../docs/reproduction.md#fresh-trials-for-the-paired-studies). Set the following variables in each job. Run [one worker](../../extension/rare_categories.py) for each index 0 through 47, then run the [analysis](../../extension/rare_categories_summary.py) and its replay once.

```bash
export JAVA_HOME="$ci_typed_runtime/java" CI_BENCHMARK_FFCI_JAR="$ci_typed_runtime/tetrad.jar"
export PYTHONPATH="$ci_typed_runtime/python${PYTHONPATH:+:$PYTHONPATH}"
ci_trial extension.rare_categories "$work/rare-raw" "$index"
# After all blocks finish
ci_trial extension.rare_categories_summary "$work/rare-raw" "$work/rare-summary" --pack "$work/rare.tar.gz"
ci_trial extension.rare_categories_summary "$work/rare.tar.gz" "$work/rare-check" --verify-dir "$work/rare-summary"
```

The [record](summary.json) identifies the source and original archive on the compute cluster. Replaying a packed archive checks every sample and seed and repeats one call in each of 48 cells. New runs change the resource columns and archive digest. [Rates, costs, warnings and failures](rates.csv) include worker peak memory across calls. Each worker runs one method.
