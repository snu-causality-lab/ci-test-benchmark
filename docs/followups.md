# Reproduce the follow-up studies

The [release guide](reproduction.md) covers the public trial archives through v2.19.0. The following analyses extend those results. Each link gives a question, numerical estimates, assumptions, tables and commands. Use a fresh directory per study. A calibration reference contains separate simulated null datasets. A training graph supplies true edges for threshold selection. Neither is ordinarily available when discovering a graph from observational data.

## Which evidence is independent?

| Question | Data and selection | What can be replayed |
| --- | --- | --- |
| [Does reselecting a GCM penalty explain the sign effect?](../results/paired-grid/cv/fresh/swap/README.md) | New analysis of the earlier 2,000 replication pairs. Swaps penalties across responses. | Use the public v2.17.0 archive. |
| [Does the power ordering reverse?](../results/shared-parent/repeat/README.md) | Two settings chosen on earlier results, then 4,000 new datasets, including new calibration nulls. | Regenerate 40 blocks from the [local design](parent-repeat-plan.md). |
| [Does breaking ties change measured power?](../results/shared-parent/ties/README.md) | The same archived samples under another rank rule. Intervals condition on the realized null reference. | Use public v2.13.0, v2.14.0, v2.17.0 and v2.18.0 archives. |
| [Do rare categories cause more failures at fixed n?](../results/rare-categories/README.md) | Six settings selected from the earlier comparison. Fresh samples paired across category probabilities and nested across sizes. | Regenerate 48 blocks from the [local design](rare-categories-plan.md). |
| [Does threshold choice explain an F1 advantage?](../results/frequency/large-rcot/selected/README.md) | Additional observations for the 24 training graphs, previously evaluated 48 graphs. Removing zero was a follow-up. | Regenerate 24 training blocks and use the v2.11.0 archive. |
| [What happens to small HSIC probabilities?](../results/frequency/large-rcot/tail/README.md) | Reuses all 72 graph identities and samples after observing selection at the edge of both grids. | Regenerate 72 blocks with the pinned backend. |

The study designs were fixed locally. These additions have no public preregistration. Intervals apply to the contrasts specified in each study. They do not cover all the decisions to inspect, highlight or extend particular results across this repository.

## What can a reader verify?

* **Check the tables.** From the repository root, run `python -m pytest -q tests/test_followup_tables.py`. It checks the stored tables against their hashes and recomputes key claims without loading the trial archives. It cannot validate individual raw calls.
* **Replay released trials.** For the penalty and tie analyses use the original public data, then compare every output byte with the checked-in tables using `--verify-dir`.
* **Regenerate trials.** Four studies include generation code with original trial archives retained on the compute cluster. Their summaries record archive hashes. Those exact trial archives are unavailable in the public release. Use the [Linux environment](reproduction.md#fresh-trials-for-the-paired-studies) and each study's instructions. The commands pack a new archive and replay it to check consistency. Compare the regenerated tables to the stored results with the commands below. Times, memory, archive hashes and floating-point tails can vary across environments.

## Compare a regenerated study to this checkout

Use the output directory from each study's packing step. The [comparison script](../extension/compare_followup.py) checks both sets of table hashes and the analysis metadata. It requires exact agreement on the reported data, including decision counts, failures, warnings and cutoff values. It allows a different raw archive digest, CPU time, elapsed time and peak memory. A mismatch identifies a difference to inspect. Even small changes in floating-point results can matter for tail probabilities.

```bash
python -m extension.compare_followup repeat "$work/repeat"
python -m extension.compare_followup rare "$work/rare-summary"
python -m extension.compare_followup training "$work/hsic-summary"
python -m extension.compare_followup tail "$work/tail"
```

[Return to the overview](../README.md) · [Detailed comparisons](../EVIDENCE.md) · [Measurement protocol](protocol.md)
