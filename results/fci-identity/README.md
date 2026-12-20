# FCI with latent variables and untransformed observations

FCI estimates a partial ancestral graph (PAG). This comparison uses 64 datasets of n = 180 per graph. Fixed CI queries measure Type I error and power. Adaptive FCI runs measure adjacency and endpoint recovery, exact PAG recovery, and CI query counts.

The table shows mean adaptive results for the latent double collider. The full metrics also include the latent noncollider chain, endpoint and arrowhead precision, and CI request counts including reuse. The oracle CRT uses the true conditional law.

| Configuration | Adjacency recall | Arrowhead recall | Exact PAG | Unique CI queries |
| --- | ---: | ---: | ---: | ---: |
| Fisher Z | 100.0% | 96.9% | 93.8% | 10.50 |
| causal-learn median-RBF KCI | 100.0% | 96.1% | 92.2% | 10.44 |
| Local-density CRT | 91.7% | 75.0% | 73.4% | 10.00 |
| Oracle CRT | 90.1% | 65.6% | 59.4% | 9.92 |

[Fixed queries and adaptive results](fci-metrics.csv) · [Paired differences](fci-paired-differences.csv) · [Monotone observation run](../fci-monotone/README.md) · [Graph settings](../verification/graph-configs.json) · [Causal discovery results](../README.md#causal-discovery)
