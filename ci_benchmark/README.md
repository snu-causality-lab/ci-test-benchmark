# Benchmark source

Start with [`methods.py`](methods.py) for the test interface and registry. Each configuration lists its supported data, backend, and effective settings. The [configuration catalog](../results/catalog/README.md) makes those settings easier to browse.

- [Cold runner](runner.py) and [reusable-worker runner](accuracy.py) execute paired calls. [Metrics](metrics.py), [calibration](calibration.py), and [paired bootstrap](bootstrap.py) summarize the output.
- [Development generators](dgps.py), [holdout generators](holdout_dgps.py), and [published-design generators](paper_dgps.py) provide synthetic populations.
- [PC-Stable](graph.py), [typed PC-Stable](typed_graph.py), and [FCI](fci_graph.py) exercise CI tests during causal discovery.

[Run the benchmark](../docs/reproduction.md) · [Project overview](../README.md)
