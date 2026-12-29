# Selection on new DAGs with monotone parent effects

Does the [fixed-query rule](graph-selector-plan.md) choose a configuration within .01 mean adjacency F1 of the best observed configuration on new data? Freeze one nonlinear additive model and the ten configurations before generating any results. We have seen the sine experiments. Both the structural equations and the graph draws change here, so this comparison cannot isolate either change.

## Graphs and observations

Use the [layered DAG generator](../extension/large_graphs.py) and [graph parameters](../suites/nonlinear-graphs.json) with a new master seed 2026123008. For each graph ID 0–71 use separate children of NumPy SeedSequence([master seed, ID]) for the graph and the innovations. Generate 20 nodes in five layers with permuted labels, the original three parallel paths, sparse or dense edge sampling (.4 or .7) and signed weights with uniform magnitude from .55 to 1. Generate 256 independent rows per graph in topological order.

$$X_j = \sum_{i\in\mathrm{pa}(j)} w_{ij}\tanh(X_i) + \varepsilon_j,\qquad \varepsilon_j\overset{\rm iid}{\sim}N(0,1).$$

Each parent's effect is monotone, increasing or decreasing with the sign of its coefficient. There is no further transformation. Use 12 training and 24 evaluation DAGs per density. Verify that labeled structures differ from the earlier 72 graphs. Each graph has one dataset shared across configurations. Add 1,000,000 to the graph ID in the existing query, feature and CV fold seed rules.

## Fixed choices

Use α = .05. Break ties in the following order from the [search comparison](../extension/graph_settings_scores.py).

1. Balanced KCI with the wide rule and Gamma approximation
2. Kernel ridge GCM with five-fold prediction cross-validation
3. Causal-learn empirical KCI
4. Kernel ridge GCM with penalty .001
5. Causal-learn median KCI
6. Kernel ridge GCM with penalty .0001
7. RCIT with 25 then 100 conditioning features
8. RCoT with 25 then 100 conditioning features

On training graphs use the [DAG-defined questions](graph-queries-plan.md). Give equal weight to correct nonrejection on the nonempty first population separators and rejection on the order-matched direct edges, counting errors as incorrect. Choose by the largest mean of these scores over training graphs. On evaluation graphs run each configuration in PC-Stable through order three with the same raw HSIC at order zero and 25,000 queries per search. Assign failed searches zero adjacency F1. Make no selections from the evaluation searches.

Compare the selected mean adjacency F1 to the highest observed evaluation mean over all ten settings. As a secondary check, repeat both steps within empirical KCI, median KCI and GCM .0001. Report the point shortfall, the .01 descriptive margin and the fraction of resamples choosing the original setting, flagging at least .80. Use 4,000 paired whole-graph resamples [as before](graph-queries-plan.md), within density and independently by split. Repeat selection and the evaluation maximum in each draw. Report pointwise 95% percentile intervals and differences from each fixed setting. Neither threshold establishes equivalence. A maximum can be optimistic and the resampled shortfall can have a point mass at zero.

The [runner](../extension/monotone_graph.py) uses a single CPU per graph and a seeded configuration order. Record the source and design digests, data fingerprints, calls, warnings, failures, CPU and elapsed time and cumulative worker peak memory. Replay each search from its p-values, verify the common marginal calls and repeat numerical checks for each method on both splits and densities.
