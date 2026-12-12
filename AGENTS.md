# Repository guide

| Material | Owner |
| --- | --- |
| Overview and results | `README.md` and `results/README.md` |
| Experimental design and measurement | `docs/protocol.md` |
| Installation and reproduction | `docs/reproduction.md` |
| Configuration IDs and exact settings | `ci_benchmark/methods.py` and its adapters |
| Schedules, seeds, and alternatives | `suites/` |
| Tests and compact evidence | `tests/` and `results/` |

Keep test selection, DGP generation, method calls, and aggregation independent of scheduler configuration. The manifest owns each suite's sample sizes and splits. Regenerate the implementation inventory when a configuration changes.

Use the [reproduction quickstart](docs/reproduction.md#quickstart) for a bounded smoke check. For backend changes, run focused tests with the pinned native libraries available and record any dependency skips. Use compute nodes for sustained runs and the full suite.

Preserve frozen manifests and archived results. Record a fresh manifest and source snapshot when a workload or implementation changes. Compare replay inputs by hash and keep unsuccessful calls in the scheduled denominator. Store raw results and environments outside this working tree. Commit compact result tables and reproducibility records.
