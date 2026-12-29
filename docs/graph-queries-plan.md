# Can performance on fixed queries predict adjacency recovery?

This retrospective comparison uses the 72 graphs of the [frequency experiment](frequency-plan.md). We already know the search outcomes for [empirical KCI and kernel ridge GCM](../results/frequency/README.md) and [raw Fisher Z](../results/frequency/fisher/README.md). The [manifest](../suites/graph-queries.json) fixes the query design before the new calls. We compare only these three configurations, which all have search results for the same 20-node DAGs at n = 256 and all three frequencies. All searches use HSIC for marginal tests. Fix α at .05 for the queries and the searches.

## Questions defined by each DAG

Use the generating graph alone to run PC-Stable through order three with exact d-separation. Keep the first separating set for every pair removed at orders one through three. The DAG implies conditional independence for these queries. Exclude marginal questions. Check that the resulting skeleton equals the generating skeleton.

For each direct edge in sorted endpoint order, draw a conditioning order with replacement from the list of retained separator sizes in sorted endpoint order. Choose that many distinct columns uniformly from the other 18 nodes. Seed NumPy PCG64 by query seed and graph ID. A direct edge guarantees d-connection. We score its rejection as edge recall without assuming that d-connection alone proves statistical dependence. This samples the orders in the same proportions in expectation. It does not reproduce the sets an estimated graph would supply.

Use the same questions across all methods and frequencies for each graph. Verify the labels by both Bayes-ball and ancestral moralization. On the same simulated observations check every overlapping p-value and decision against the archived search. Report how often the actual search reached each class and how often it rejected fixed nulls among reached and unreached queries. The split conditions on the data and is descriptive. The full fixed list estimates rejection independently of whether the search reached a question.

## Selection and evaluation

For each method and graph average two proportions with weight one half each, correct nonrejection on the null list and rejection on the direct edges. Count failures as incorrect in either class. Report completion, native rejection and worst-case bounds. At each frequency select by highest mean balanced accuracy on the 24 training graphs, breaking ties by manifest order. Evaluate the selected method by mean PC-Stable adjacency F1 on the other 48 graphs. Give equal weight to each graph. Report the other candidates and the shortfall from the largest observed evaluation mean. Check whether the point shortfall is at most .01 at all three frequencies.

Use the original 4,000 paired graph bootstrap samples within density and split, repeating selection and the evaluation maximum in each sample. Report pointwise percentile intervals, selection frequencies and paired differences against each fixed method. The maximum is an optimistic reference. At ties and near ties the bootstrap distribution of the shortfall can pile up at zero. These resamples describe stability within the design and do not validate the selector on a new population.

Each one-CPU task handles one graph, frequency and method. Keep all calls with status, p-value, wall and process CPU time, warnings and peak worker memory. Separate the cost of fixed queries from the earlier time spent searching.
