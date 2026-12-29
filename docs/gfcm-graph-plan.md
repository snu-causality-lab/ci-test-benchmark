# A comparison with GFCM on the curved structural equations

The [original graph experiment](nonlinear-graphs-plan.md) used six tests. Four focus on partial correlations or residual covariance and may be poorly suited to these alternatives. We added the [author implementation of GFCM](ci-tests/gfcm.md) after seeing the original results because it tests additional residual features and had already been used in the other discovery studies.

Use all 48 curved evaluation graphs with the original 256 observations. Keep the original graph labels and search depth, and use the adapter defaults on continuous variables, including the marginal queries. Set α to 0.10 for both GFCM and empirical KCI. The six original methods all selected this value in the curved model. This single threshold gives GFCM no opportunity to tune. No new training or structural equations enter the comparison.

The primary outcome is mean KCI minus GFCM adjacency F1, paired by graph, with 4,000 density-stratified bootstrap resamples. Report collider F1 for the entire search, completion, costs and query counts as secondary outcomes. Score incomplete searches as zero. If the interval includes zero the ordering is uncertain. A claim about the wider set of CI tests would require additional designs.

Use the [manifest](../suites/gfcm-graph.json) and one CPU for each of 48 tasks. Record all query responses and compare the input hashes with those of the original KCI study. Verify search decisions from the recorded traces.
