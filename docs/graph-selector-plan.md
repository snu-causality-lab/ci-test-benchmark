# Does the fixed-query choice survive a larger set of configurations?

We have already seen the [ten adjacency scores](../results/frequency/settings/README.md) and [three-candidate selection](../results/frequency/queries/README.md). Keep the [original scoring rule, fixed questions and bootstrap](graph-queries-plan.md) and restrict attention to the two frequencies with matched searches for all ten configurations, ω = .4 and 1.6. Use n = 256 and α = .05 throughout. This is a retrospective test of the rule on a larger candidate set. The evaluation data have influenced the study design.

Use the same 24 training and 48 evaluation graphs, with each graph in the same split at both frequencies. Average specificity on the fixed nulls and recall on the direct edges, giving each class half the weight and each graph equal weight. Count a failed test as incorrect. Break ties in this order, using the [search configurations](../extension/graph_settings_scores.py).

1. Balanced KCI
2. GCM with prediction cross-validation
3. Empirical KCI
4. GCM with penalty .001
5. Median KCI
6. GCM with penalty .0001
7. RCIT with 25 then 100 conditioning features
8. RCoT with 25 then 100 conditioning features

Compare the choice to the highest observed mean adjacency F1 on the 48 evaluation graphs. Retain the .01 descriptive margin. Report how often the same setting is selected in 4,000 paired resamples of graphs within density and split. Also flag frequencies with at least 80% reselection, a suggested diagnostic with no guarantee for future data. Check what happens when training at the other frequency. Report rejection on the fixed direct edges separately from the fixed nulls. Neither class reproduces the adaptive queries made during graph search.

Reuse the fixed calls for empirical KCI and GCM .001 on both splits, and all remaining evaluation nulls. Collect the eight missing configurations on both classes in training and on direct edges in evaluation. Verify overlaps with the archived searches. Keep the original query seeds for the two random feature ports and the original fold seed per graph for GCM. Run one graph and frequency per single-CPU worker with the setting order shuffled deterministically. Record errors, warnings, CPU and elapsed time and worker peak memory. The [trial script](../extension/graph_selector.py) fixes the schedule.
