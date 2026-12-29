# Can the choice of CI test transfer to nonlinear graph recovery?

This [follow-up](../suites/nonlinear-graphs.json) responds to a limitation of the earlier [monotone observation study](../results/large-graphs/README.md). Its nonlinear transformation preserved a Gaussian copula. Here the nonlinearity enters each structural equation. We chose the design after seeing the earlier study and before generating these graphs.

## Paired samples

Use the [layered generator](../extension/large_graphs.py) with five layers of four vertices. Thin three matchings per consecutive pair of layers with retention probabilities 0.4 and 0.7. Preserve the three-path motif. Permute labels and choose independent random coefficient signs and uniform magnitudes from 0.55 to 1. Use a fresh seed and a separate DAG per replicate. Generate one sample of 256 observations per DAG and equation type. The two samples share all independent standard normal errors, graph edges and coefficients.

For each vertex, add its error to the sum of the weighted parent functions. The linear model uses the parent value x directly. In the curved model use sin(1.6x) + 0.7(cos(x) − exp(−0.5)) on every edge. This changes both functional form and effective signal strength. Compare tests within each model. No claim about all nonlinear systems follows from this pair. Check the skeleton and unshielded colliders recovered by a depth-three d-separation oracle for every graph. Structural d-separation does not guarantee detectable effects at finite n.

## Search and threshold selection

Run deterministic PC-Stable through conditioning order three. Freeze neighborhoods at each order and take the first separating set in lexicographic order. Use the public adapters with increasing endpoint labels, including their unconditional tests. Each stochastic CI query has a seed keyed by graph, test, endpoints and conditioning set, shared across thresholds and models. Run a fresh process per threshold. Record ordered p-values, resource costs and failures. Stop on a failed answer or a 25,000-call limit. Failed searches score zero on both F1 measures.

Compare raw and normal-score Fisher Z, OLS and kernel ridge GCM, RCoT and empirical causal-learn KCI. Report α = 0.05, 0.01 and 0.10 separately. Select one threshold per method and model on 24 training graphs using mean adjacency F1, with ties resolved in the listed order. Keep the selected threshold for collider scoring. Evaluate on 48 other graphs. The primary comparison is adjacency F1 against normal-score Fisher Z at separately selected thresholds on the curved graphs. Also report fixed thresholds, linear graphs and unshielded collider F1. Use 4,000 paired bootstrap resamples of held-out graphs stratified by density, conditional on training choices. Intervals are pointwise. Timing includes each independent search and excludes graph simulation and worker startup.
