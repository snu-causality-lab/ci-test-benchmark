# PC-Stable with mixed variables

On the mixed sinks graph with conditional Gaussian leaves, 16 datasets of n = 120 are shared across configurations. Fixed CI queries measure Type I error and power by conditioning order. The adaptive PC-Stable runs measure skeleton and unshielded collider recovery as well as the queries the search actually makes.

The table shows mean adaptive results. The oracle CRT uses the true conditional law. The full metrics give fixed-query scores, skeleton structural Hamming distance, collider precision with its inclusion counts, and elapsed time.

The [separating sets](../discovery/old/README.md) explain the zero collider recall. The [sample-size comparison](../discovery/README.md#why-did-pc-stable-miss-the-collider) follows the same graph with five other configurations.

| Configuration | Skeleton precision | Skeleton recall | Collider recall | CI queries |
| --- | ---: | ---: | ---: | ---: |
| Typed CMIknnMixed | 95.1% | 57.3% | 0.0% | 41.69 |
| Typed local CRT | 97.9% | 54.2% | 0.0% | 35.81 |
| Oracle CRT | 100.0% | 55.2% | 0.0% | 35.69 |

[Fixed queries and adaptive results](graph-metrics.csv) · [Paired differences](graph-paired-differences.csv) · [Graph settings](../verification/graph-configs.json) · [Other PC-Stable runs](../README.md#pc-stable)
