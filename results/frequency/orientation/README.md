# Can the recorded collider decisions define a CPDAG?

**Only 8 of 1,344 searches gave a valid completed partially directed acyclic graph (CPDAG) when we required every recorded collider decision to hold.** All 1,336 invalid outputs already contained opposing directions at the collider step. No KCI search yielded a valid CPDAG under this rule. The data therefore provide no paired CPDAG structural Hamming distance (SHD) comparison between KCI and GCM.

This retrospective analysis replays [PC-Stable](../README.md) on the same 48 evaluation DAGs with 20 nodes. It uses frequencies 0.4 and 1.6, α = .05 and .10, and at most three conditioning variables. It makes no new CI calls. Every search completed. Invalidity here means the declarations cannot all hold in a single DAG with the estimated skeleton.

[Resolving conflicts with a vertex order](resolved/README.md) gives a second analysis. It keeps every skeleton but allows individual collider decisions to change. All 1,344 searches then yield valid CPDAGs under both tie priorities.

## When adjacency and collider F1 disagree

At n = 1,024, ω = 1.6 and α = .10, [balanced KCI led fixed GCM in adjacency F1 and trailed it in unshielded collider F1](../balanced/README.md). We compared the edge states with the true CPDAG on all 48 graphs, keeping conflicts visible. Each entry below is a mean over graphs except the last column. Lower counts of errors favor the procedure.

| Conditional test | Adjacency F1 | Collider F1 | Missing or extra edges | Conflicts on shared edges | Total pair disagreements | Valid CPDAGs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced KCI | .889 | .345 | 7.73 | 19.69 | 30.29 | 0/48 |
| Empirical KCI | .968 | .490 | 1.92 | 19.65 | 24.08 | 0/48 |
| Kernel ridge GCM, .001 | .778 | .394 | 12.38 | 9.96 | 25.56 | 0/48 |

Balanced KCI made 4.65 fewer adjacency errors per graph than fixed GCM, but had 4.73 more pair disagreements after orientation [simultaneous 95% interval +3.46, +5.99]. Empirical KCI had 1.48 fewer disagreements than fixed GCM [−2.71, −0.25]. **These comparisons describe the recorded edge states, including conflicts.** A method that misses more adjacencies has fewer shared edges on which to incur orientation errors. The disagreement count cannot establish which method would recover a better CPDAG under a conflict resolution policy.

The same limitation applies to the [lower-frequency comparison](../cv/README.md). At n = 256, ω = 0.4 and α = .10, balanced KCI had higher adjacency F1 than both GCM fits. All four procedures produced incompatible collider decisions on every graph. Even perfect skeleton recovery allows conflicts. On graph 12 at n = 1,024, ω = 0.4 and α = .05, fixed GCM recovered all 28 adjacencies without adding any, yet 18 edges received opposing directions. [Per-search results](trials.csv)

## Which decisions conflict?

On the **final skeleton**, marginal HSIC decisions alone support opposing directions on at least one edge in 1,323 of the 1,344 searches. Allowing separators of size one covers all 1,336 searches with conflicts. The conditional test affects which edges survive, so these counts do not describe a search stopped at order zero or isolate a causal effect of HSIC.

| Largest separator allowed for each opposing request | Searches with a conflict | Conflicting edges across searches |
| --- | ---: | ---: |
| Empty | 1,323 | 19,842 |
| One variable | 1,336 | 24,273 |
| Two variables | 1,336 | 24,725 |
| Three variables | 1,336 | 24,780 |

All 88 searches with an exactly recovered skeleton contained at least one conflict. On graph 12, fixed GCM recovered every adjacency at n = 1,024, ω = 0.4 and α = .05. Consider the edge between nodes 1 and 6, using the stored zero-based labels.

* The test of nodes 1 and 12 given node 19 returned p = .108. The separator excludes node 6, so the triple requests 1 → 6 ← 12. The true graph has this collider.
* The marginal test of nodes 6 and 8 returned p = .374. The empty separator excludes node 1, so the triple requests 6 → 1 ← 8. The endpoint pair remains d-connected in the true graph.

Both calls removed a nonedge, yet one recorded separator blocked no path between its endpoints. The two requests for the shared edge cannot both hold. A failure to reject at order zero can thus change the collider decision even when the adjacency decision is correct.

[All 18 conflicting edges on graph 12](conflicts/witness.csv) · [By configuration](conflicts/fixed.csv) · [By search](conflicts/trials.csv) · [Pooled counts](conflicts/summary.json)

## Why the rule is stringent

For each unshielded triple A–B–C, PC-Stable records the first separating set for A and C in sorted search order. If that set excludes B, the triple requests A → B ← C. Another triple B–C–D can request B → C ← D. The shared edge would then need to point both ways. Each decision can receive credit separately in collider F1, although no DAG can realize the pair.

The [replay](../../../extension/frequency_orientation.py) checks the ordered CI traces, first separating sets, skeletons and original F1 scores. It applies all collider requests together, then Meek rules R1–R3 in simultaneous rounds on undirected edges. An edge with opposing requests stays flagged. It supplies no direction for further propagation. We do not break ties by node order, discard declarations or search for alternative separators.

We require a DAG extension with exactly the requested unshielded colliders. The implementation checks this by Dor–Tarsi sink elimination. For every extendible pattern, including each generating DAG's pattern, it tests both directions of each edge separately under the original collider constraints to verify the compelled directions. [Tests](../../../tests/test_frequency_orientation.py) also compare against all 185 four-node Markov equivalence classes. The [diagnostic counts](fixed.csv) can overlap when an output contains several types of conflict.

## Distances, missing comparisons and uncertainty

**CPDAG SHD** counts one edit per unordered pair whose state differs from the true CPDAG. A reversal costs one edit, as does changing a directed edge to an undirected edge or vice versa. The only valid outputs came from [fixed and cross-validated GCM](../cv/README.md) at n = 256, ω = 1.6 and α = .05. Both were valid on the same four graphs, three sparse and one dense. Mean CPDAG SHD on those four was 23.25 for fixed GCM and 22.75 for cross-validated GCM. The paired difference of −0.50 applies only to this selected subset. Of 4,000 bootstrap draws, 58 contained no jointly valid graph, so we withhold the interval. The other 35 comparisons had no jointly valid graph at all. Blank cells indicate unavailable estimates or intervals.

**Pair disagreements** (`mark_shd`) count every missing or extra adjacency once. On edges present in both graphs, a reversal, a directed versus undirected mismatch or an unresolved conflict each counts once. This diagnostic includes every search. For invalid outputs the `lower` and `upper` columns allow every shared edge to agree or disagree while holding the skeleton fixed. They give coarse bounds without assuming that the extremes are attainable. For balanced KCI minus fixed GCM at n = 1,024, ω = 1.6 and α = .10, the range is −24.77 to +24.35 edits per graph. These bounds leave the ordering unresolved.

The [paired differences](contrasts.csv) subtract the right procedure from the left. We resampled whole graphs within density 4,000 times using common draws across settings. Pointwise 95% intervals use bootstrap percentiles. We withhold intervals for constant bootstrap results and for conditional means with any empty resample. The simultaneous 95% intervals above use the maximum absolute standardized bootstrap deviation across all 36 comparisons of pair disagreements. They condition on these graphs' generating design, the chosen settings and the orientation rule.

## Reproduction

Use the [single-CPU setup](../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) from the repository root. Place the following four archives together in the [paired replay directory](../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches). The [record](summary.json) lists the SHA-256 digests. The command checks the archives and reproduces all three CSVs and the JSON record in a fresh output directory.

- [frequency-v2.9.0.tar.gz](../SHA256SUMS)
- [size-graph-v2.11.0.tar.gz](../../paired-grid/cv/SHA256SUMS)
- [balanced-graph-v2.12.0.tar.gz](../balanced/SHA256SUMS)
- [cv-graph-v2.13.0.tar.gz](../nulls/SHA256SUMS)

```bash
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.frequency_orientation "$archives" "$work/orientation" \
    --verify-dir results/frequency/orientation
ci_trial extension.orientation_conflicts "$archives" "$work/conflicts" \
    --verify-dir results/frequency/orientation/conflicts
```
