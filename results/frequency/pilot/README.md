# Can pilot PC-Stable searches guide test selection?

The candidate set excludes stopping after marginal screening. At ω = 1.6, [choosing a smaller HSIC threshold](../baseline/lower/README.md) gave F1 of .903 on the same evaluation graphs. This used a wider threshold grid than the pilot, which held α at .05. The ten-setting maximum is specific to that candidate list.

**Selecting by pilot adjacency F1 chose the highest observed evaluation mean in all three settings.** The two rules agreed at each sine frequency and chose different KCI configurations across frequencies. On tanh graphs, pilot searches chose cross-validated GCM and fixed queries chose median KCI. The estimated gain was .0131 F1, with a paired 95% interval reaching zero.

This comparison requires **labeled training graphs from the target mechanism**. We designed it after seeing the evaluation scores and the earlier choices. The results describe these simulations and leave transfer to a new population open.

## Which choices changed?

Each rule used 24 training graphs. The table shows how often each choice returned in resamples and its mean adjacency F1 on 48 separate evaluation graphs. The last column gives the paired F1 difference with a pointwise 95% interval.

| Mechanism | Pilot choice (reselection) | F1 | Fixed-query choice (reselection) | F1 | Pilot − fixed |
| --- | --- | ---: | --- | ---: | ---: |
| Sine, ω = .4 | Balanced KCI (93.3%) | .8715 | Balanced KCI (69.725%) | .8715 | .0000 [−.0042, .0052] |
| Sine, ω = 1.6 | Empirical KCI (99.05%) | .8967 | Empirical KCI (66.425%) | .8967 | .0000 [.0000, .0364] |
| Tanh | GCM with cross-validation (90.775%) | .9453 | Median KCI (85.0%) | .9323 | +.0131 [.0000, .0231] |

Pilot selection met both [descriptive criteria](../../../docs/pilot-search-plan.md) in each setting, with an observed shortfall of at most .01 from the highest mean and at least 80% reselection. The fixed-query rule missed the reselection criterion at both sine frequencies and the shortfall criterion on tanh graphs.

The pilot's estimated shortfall was zero in all three settings. The respective 95% intervals were [0, .0062], [0, 0] and [0, .0148]. **A shortfall of zero occurs whenever the selected setting also leads on the resampled evaluation graphs.** At ω = 1.6 this occurred often enough that both percentile endpoints were zero. Other choices still occurred in training resamples. A paired difference can also be zero whenever the two rules agree.

## Design and cost

The ten candidates were balanced, empirical and median KCI, kernel ridge GCM with penalties .001, .0001 or five-fold prediction cross-validation, and RCIT and RCoT with 25 or 100 conditioning features each. Every search used 20 nodes, n = 256, α = .05, marginal HSIC and conditioning sets of up to three variables. The pilot rule maximized mean training adjacency F1. The [fixed-query rule](../selector/README.md) maximized mean balanced accuracy on graph-defined nulls and one question per true edge. See the [separate HSIC comparison](../baseline/README.md) for threshold selection.

We resampled whole graphs 4,000 times within density, independently by split, keeping the two rules and ten settings paired. Each draw repeated both choices and the evaluation maximum. The observed maximum can be optimistic. The sine settings share DAGs and innovations. The [tanh study](../monotone/README.md) changed both the DAGs and the equations.

All 720 training searches completed. They made 444,575 calls, including 136,800 marginal calls. Across the same settings, fixed training used 99,210 calls. Pilot searches consumed 2.28 CPU hours and 10.13 summed worker hours. Each worker ran ten settings on one CPU. Wall time includes machine load and the peak of 136.1 MiB is cumulative within a worker. RCIT and RCoT recorded warnings.

We replayed all searches, checked the common marginal answers, made 213 numerical spot checks and matched the scores and edge losses of 120 overlapping training searches. Evaluation reused the original scores.

[Choices and shortfalls](selection.csv) · [Paired differences](paired.csv) · [All candidates and training costs](candidates.csv) · [Individual searches](trials.csv) · [Checks and input hashes](summary.json)

Use the [replay instructions](../../../docs/reproduction.md#replay-the-marginal-baselines-and-wgcm) and [checksums](SHA256SUMS) for `pilot-search-v2.18.0.tar.gz`.
