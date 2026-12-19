# Typed cold cost

Each case uses five evaluation nulls, five alternatives, and one reference null. Each CI call has a fresh worker on one logical CPU. Worker wall time includes loading the backend and converting data. Isolation wall time also includes process setup. Peak RSS is for the worker process. The timing distributions in the accuracy table come from reusable workers.

[Wall time, CPU time, RSS, and completion](metrics.csv) · [Resource verification](../cost-verification.json) · [Input hash verification](../cost-splits.json) · [Manifest](../../../suites/typed-mixed-cost.json) · [Comparison overview](../README.md)
