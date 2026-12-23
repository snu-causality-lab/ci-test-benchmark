# Earlier mixed-sinks searches at n = 120

The [original comparison](../../graph-mixed/README.md) used three methods on 16 shared datasets. The [follow-up](../../gfcm-ffci/graphs/README.md) used three methods on 32 other datasets. The [reconstruction](../../../extension/diagnose_mixed_colliders.py) checks both raw files against the published SHA-256 hashes, then derives the collider decisions from the saved skeleton and separating sets.

| Outcome for 0 → 2 ← 1 | Searches |
| --- | ---: |
| Only edge 0–2 missing | 2 |
| Only edge 1–2 missing | 90 |
| Both incident edges missing | 52 |
| Both incident edges present | 0 |

The missing-edge categories take precedence over shielding and orientation. A blank conditioning set in the separating-set table means an unconditional test. Each pair contributes its saved separator only when that edge was removed. The archives do not contain a full ordered list of all tested conditioning sets.

In the follow-up, FFCI removed edge 1–2 given 3 in 26 of 32 searches and GFCM in 25 of 32. The [conditional probability tables](../../../ci_benchmark/typed_graph.py) help explain why the dependence is hard to detect. Marginalizing over node 0 gives P(X₂ = 1 | X₁ = 0) = .3545 and P(X₂ = 1 | X₁ = 1) = .6199. The odds ratio for nodes 1 and 2 is 2.97 marginally. Within the two strata of their common child 3 it drops to 1.58 and 1.40, respectively. Both strata retain dependence.

[Counts by test](collider-losses.csv) · [Separating sets](separating-sets.csv) · [Input hashes](verification.json) · [New sample-size experiment](../README.md#why-did-pc-stable-miss-the-collider)
