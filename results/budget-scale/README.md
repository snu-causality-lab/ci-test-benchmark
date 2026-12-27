# CI tuning budgets and parallel query throughput

**The 15 CPU-second tuning rule changed three of five defaults. Only two of the 20 method-by-target pairs met the original Type I error criterion after selection, compared with three using defaults.** Each pair uses one method on one of four target mechanisms. All 67,200 grid calls on 3,360 datasets and all 648 measured throughput calls completed.

[Development choices](selection.csv) · [Target comparisons](comparison.csv) · [All settings](rates.csv) · [Large samples](throughput.csv) · [Individual batches](batches.csv)

| Method | Rounds within 15 seconds | Setting used | Native Type I error across four targets |
| --- | ---: | --- | ---: |
| KCI | 14 | Median on endpoint kernels | 8.13–16.88% |
| RCIT | 24 | 25 features | 10.63–63.75% |
| RCoT | 24 | 100 features, fallback | 13.13–35.63% |
| GCM with kernel ridge | 40 | 0.01 | 6.25–73.75% |
| Fitted CRT with local density estimation | 10 | 0.5, fallback | 8.13–15.63% |

The reported ranges cover four estimates based on 160 null datasets each. All five methods fell back to their defaults under the 3-second budget. At 60 seconds every method could complete all 40 rounds. No KCI setting then met the development criterion, so the 60-second rule reverted to the empirical default. With just 14 rounds, the two leading eligible KCI settings had tied and grid order decided the choice.

On the transformed Gaussian copula, the selected GCM penalty attained **73.75% native Type I error**, up from 6.88% and 7.50% on its two development mechanisms. With separate target reference nulls, the default and selected penalties attained 5.63% and 3.75% Type I error. Their power against directional dependence was 75% and 0%, a selected-minus-default difference of −75 percentage points (paired 95% interval −85.83 to −59.17). For KCI on the sign-switching alternative, matched power rose from 19.17% to 32.50% (difference +13.33 points, interval +1.67 to +21.67). Matched Type I error also rose, from 3.75% to 7.50%. These examples illustrate the variability across targets and settings.

## Choosing a setting

Each method has four candidates. The first column of settings gives the benchmark default. The RCIT and RCoT comparison with 25 features reproduces the [feature count in the paper](../sensitivity/README.md#what-the-source-papers-tested) using the same Python port. The KCI grid covers bandwidth choices. The original study's GP fit appears in the [separate sensitivity study](../sensitivity/README.md).

| Method | Default | Three additional settings |
| --- | --- | --- |
| KCI bandwidth | Empirical | Median on all kernels, on the two endpoint kernels, or on Z alone |
| RCIT features for Z | 100 | 25, 50, 200 |
| RCoT features for Z | 100 | 25, 50, 200 |
| GCM kernel ridge penalty | 0.001 | 0.0001, 0.01, 0.1 |
| Fitted CRT with local density estimation | 0.5 | 0.3, 0.7, 0.9 |

For CRT, the parameter is the exponent in the number of nearest neighbors, `max(2, ceil(n_train ** exponent))`. All settings share the training split and score, with 199 conditional resamples.

We developed the choices on linear Gaussian and post-nonlinear simulations. A round uses all four settings on the same four null datasets and three datasets per alternative in each development mechanism. Each method gets the longest prefix of complete rounds within its recorded CPU budget. The primary budget is 15 CPU seconds, with checks at 3 and 60 seconds and at all 40 rounds. This replay charges failed calls and excludes imports, data generation and diagnostic reference draws. The cost of an unfinished round under a live deadline is unknown.

After at least ten rounds, a setting must complete every development call in the prefix and reach a nominal 5% null rejection rate within 2.5% to 7.5% in each mechanism. We choose the largest mean native power across four development alternatives, breaking ties in grid order. The default applies if too few rounds fit or no setting qualifies. This screen on noisy estimates provides no guarantee of error control.

## Evaluating the choices

The four target mechanisms were excluded from tuning. They use heteroskedastic noise, nonlinear interactions with threshold effects, a transformed Gaussian copula, and dependence between residual magnitudes. These are established benchmark generators with fresh draws. Each of the six mechanisms uses 160 observations per dataset, 160 independent reference null datasets, 160 evaluation null datasets and 120 datasets for each of two alternatives.

The first run exposed a missing generator combination. The historical post-nonlinear generator accepts only constant latent correlation. The [runner](../../extension/budget_scale.py) now applies the prespecified sign change at zero in the first conditioning variable to the latent correlation, keeping both conditional margins fixed. We kept the design unchanged and reran the full workload. The [tests](../../tests/test_budget_scale.py) independently reconstruct that alternative.

[Target comparisons](comparison.csv) report the selected setting, attained Type I error, power and difference from the default, in fractions. The native comparison uses the test's p-value directly. The matched comparison uses an independent reference rank with ties counted against rejection. Pointwise 95% intervals use 1,000 paired bootstrap samples with shared indices across configurations. We resample the reference, null and alternative datasets separately and hold choices fixed. The intervals omit tuning uncertainty. The hindsight row selects the highest observed native power separately for each target alternative among complete, in-band settings, leaving the entry unavailable if none qualify. It uses target outcomes and carries no paired interval.

## Independent query throughput

At 50,000 observations, four workers completed the same batches **2.59 to 3.55 times faster** than one worker. All paired p-values agreed within 1e-12 and all 5% decisions matched.

| Method | Four-worker speedup at n = 10,000 | Four-worker speedup at n = 50,000 | Median calls/s with four workers at n = 50,000 | Largest worker RSS at n = 50,000 with four workers |
| --- | ---: | ---: | ---: | ---: |
| Fisher Z | 1.97× | 2.93× | 253.62 | 123.63 MiB |
| GCM with OLS | 2.34× | 2.59× | 244.51 | 124.61 MiB |
| RCoT | 3.32× | 3.55× | 11.55 | 262.01 MiB |

We timed Fisher Z, OLS GCM and RCoT on linear Gaussian data with five conditioning variables. Each of three batches per sample size contains six null and six correlated datasets. Within a batch, one, two and four workers receive identical inputs and test seeds in aggregate. Each worker uses one physical core and one numerical thread. We rotate worker counts across batches, exclude process creation, warmup and data generation, and include dispatch through collection of answers. This measures concurrency across CI queries. Each individual test runs serially.

Speedup is the median of the three paired batch time ratios against one worker. RSS is the largest single worker's lifetime peak and includes inherited input data and warmup. These runs shared one AMD EPYC 7502 host. Concurrent activity and scheduling can affect timings. Compare worker counts within a method and sample size. The scale workload measures throughput with a small set of datasets. Use the larger accuracy experiment above to compare statistical performance.

## Reproduction

Use the [frozen design](../../suites/budget-scale.json), [recorded backends](../../docs/reproduction.md#install-the-recorded-backends) and Linux compute workers with numerical thread limits set to one. Run from the repository root. Set `work` to a writable experiment directory. The first command runs as an array indexed 0–83 with one CPU per task. The second runs as a separate array indexed 0–5 with four physical cores per task. Run the third once after both arrays finish, with a fresh output directory.

```bash
python extension/one_cpu.py -m extension.budget_scale grid "$work/grid" "$SLURM_ARRAY_TASK_ID"
python -m extension.budget_scale scale "$work/scale" "$SLURM_ARRAY_TASK_ID"
python extension/one_cpu.py -m extension.budget_scale summarize "$work/grid" "$work/scale" "$work/out"
```

The [summary](summary.json) records source and ordered shard hashes, dependency versions, hosts, failure counts and output hashes. The runs check dataset hashes, complete schedules and paired scale p-values to an absolute tolerance of 1e-12, with matching decisions at 5%. [Runner](../../extension/budget_scale.py) · [Analysis](../../extension/budget_scale_summary.py)
