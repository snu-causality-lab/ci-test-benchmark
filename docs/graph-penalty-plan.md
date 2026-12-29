# Kernel ridge penalties after marginal HSIC screening

How much does the GCM penalty affect PC-Stable adjacency recovery on the [curved structural equations](nonlinear-graphs-plan.md)? We chose this analysis after seeing the [shared HSIC results](../results/common-hsic/README.md). The evaluation graphs are separate from the graphs used to choose the penalty, but their earlier results were already known.

## A single change to the search

Use all 72 curved DAGs and their original observations. Fix α = 0.10, the threshold previously selected for both GCM and KCI, and condition on at most three variables. Replay the 190 recorded HSIC p-values per graph at order zero. For nonempty conditioning sets use the same GCM with a Gaussian kernel, median distance bandwidth and one of the four average-loss penalties from the [earlier grid](../suites/budget-scale.json). These are 0.001, 0.0001, 0.01 and 0.1, in that order. The Gram matrix penalty is 256 times the average-loss penalty. Rerun the search from the shared first step because the later queries can change with the penalty.

Require the original penalty of 0.001 to reproduce the entire ordered trace, with p-values within 10⁻¹² and identical decisions. Replay each output independently from its recorded decisions. Keep the original 25,000-query limit and count a failed search as zero adjacency F1. Report failures separately and give edge counts for completed searches.

## Selection and reporting

Choose the penalty maximizing mean adjacency F1 on 24 training graphs, breaking ties in grid order. Use 48 evaluation graphs for all reported comparisons. Report each candidate's graph-mean adjacency F1 and pooled true and false positives. Compare each candidate and the training choice with the original penalty and empirical causal-learn KCI. The KCI results come from the [same graphs and threshold](../results/common-hsic/trials.csv).

Use 4,000 paired bootstrap samples of whole graphs, keeping the number from each density fixed. Report pointwise percentile intervals conditional on the selected penalty and after repeating selection on independent training resamples. This comparison concerns the stated penalty grid and structural equations. It leaves the kernel bandwidth, GCM statistic and search threshold fixed.

## Reproduction

Use the recorded Linux environment and the [v2.7.0 archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/download/v2.7.0/common-hsic-v2.7.0.tar.gz). Run the following commands from the repository root on a compute allocation with one CPU and one numerical thread per job. Use fresh directories for the outputs. Extract once, run one task per index from 0 through 71 and summarize after all tasks finish.

```bash
python -m extension.graph_penalty extract "$archive" "$work/extracted"
python -m extension.graph_penalty run "$work/extracted/hsic" "$work/runs" "$index"
python -m extension.graph_penalty summary "$work/runs" "$work/tables" --archive "$archive"
```
