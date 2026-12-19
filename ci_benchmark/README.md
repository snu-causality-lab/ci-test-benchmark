# Benchmark source

Start with [`methods.py`](methods.py) for the test interface and registry. Each configuration lists its supported data, backend, and effective settings. [Configuration catalog](../results/gfcm-ffci/catalog/README.md)

- [Cold runner](runner.py) and [reusable-worker runner](accuracy.py) execute paired calls. [Metrics](metrics.py), [calibration](calibration.py), and [paired bootstrap](bootstrap.py) summarize the output.
- [Development generators](dgps.py), [holdout generators](holdout_dgps.py), [published-design generators](paper_dgps.py), and [typed mixed generators](mixed_dgps.py) provide synthetic populations. [Provenance](../docs/data.md)
- [PC-Stable](graph.py), [typed PC-Stable](typed_graph.py), and [FCI](fci_graph.py) exercise CI tests during causal discovery.

[Run the benchmark](../docs/reproduction.md) · [Project overview](../README.md)
