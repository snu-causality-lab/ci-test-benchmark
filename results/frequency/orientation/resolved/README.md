# Does the adjacency advantage survive conflict resolution?

**At ω = 1.6, empirical KCI produced lower CPDAG structural Hamming distance (SHD) than fixed kernel ridge GCM under both tie priorities.** Across the [eight comparisons](contrasts.csv) combining n = 256 or 1,024, α = .05 or .10 and the two priorities, empirical KCI had lower SHD on 40–46 of the same 48 graphs per comparison. All eight simultaneous 95% intervals for empirical KCI minus GCM lay below zero. At ω = 0.4, all eight included zero.

The planned main comparison used **balanced KCI** at n = 1,024, ω = 1.6 and α = .10. It made 4.65 fewer adjacency errors per graph than fixed GCM but 4.90 more orientation errors on shared edges. The mean SHD difference was +0.25 edits per graph [−2.33, +2.83]. Reversing the tie priority gave +0.04 [−2.30, +2.39]. Both intervals leave the ordering unresolved.

The [original analysis](../README.md) found conflicting collider requests in 1,336 of 1,344 PC-Stable searches. We applied one [prespecified resolution rule](../../../../docs/resolved-orientation-plan.md) to each archived skeleton, with two tie priorities and no further CI tests. Both priorities produced valid completed partially directed acyclic graphs (CPDAGs) for every search and preserved all eight previously valid CPDAGs. **Changing only the tie priority changed the CPDAG in 1,270 of 1,344 searches.**

## Where the errors came from

The table uses the primary rule, smallest label first, at n = 1,024, ω = 1.6 and α = .10. We compare with the true CPDAG of each generating DAG. Each missing or extra adjacency costs one edit. A reversed arrow or a directed versus undirected mismatch on a shared edge also costs one edit. SHD adds these two error counts. Lower is better.

| Conditional test | Adjacency F1 | Collider F1 before → after | Adjacency errors | Orientation errors | CPDAG SHD | Directed edge precision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Balanced KCI | .889 | .345 → .292 | 7.73 | 12.52 | 20.25 | .471 |
| Empirical KCI | .968 | .490 → .443 | 1.92 | 10.56 | 12.48 | .630 |
| Kernel ridge GCM, .001 | .778 | .394 → .374 | 12.38 | 7.63 | 20.00 | .615 |

F1 and error counts are means over the same 48 graphs. Rounded components may differ from the total by .01. Precision pools directed edges across graphs and counts a prediction as correct only if the target CPDAG compels that direction. A procedure that misses more adjacencies has fewer shared edges on which to make orientation errors.

Balanced KCI had lower SHD than GCM on 22 graphs, tied on five and had higher SHD on 21. Empirical KCI made 10.46 fewer adjacency errors and 2.94 more orientation errors per graph than GCM. Its mean SHD difference from GCM was −7.52 [−9.93, −5.11] with the smallest label first and −7.69 [−10.04, −5.33] with the largest first. The [two KCI configurations](../../balanced/README.md) differ in multiple implementation choices.

## Sensitivity to the tie priority

Each entry gives mean CPDAG SHD for balanced KCI minus fixed GCM in edits per graph, with simultaneous 95% intervals. Negative values favor balanced KCI. The two priorities use exactly the same skeletons.

| n | ω | α | Smallest label first | Largest label first |
| ---: | ---: | ---: | ---: | ---: |
| 256 | 0.4 | .05 | −1.75 [−3.12, −0.38] | −1.27 [−3.08, +0.54] |
| 256 | 0.4 | .10 | −1.52 [−3.63, +0.59] | −1.06 [−2.99, +0.87] |
| 256 | 1.6 | .05 | −4.92 [−6.89, −2.94] | −4.04 [−5.77, −2.32] |
| 256 | 1.6 | .10 | −3.50 [−5.83, −1.17] | −2.52 [−5.30, +0.26] |
| 1,024 | 0.4 | .05 | +0.17 [−1.17, +1.51] | −0.10 [−1.70, +1.49] |
| 1,024 | 0.4 | .10 | +0.38 [−1.71, +2.46] | +0.21 [−1.40, +1.81] |
| 1,024 | 1.6 | .05 | −1.00 [−3.27, +1.27] | +0.23 [−2.16, +2.62] |
| 1,024 | 1.6 | .10 | +0.25 [−2.33, +2.83] | +0.04 [−2.30, +2.39] |

At n = 256 and ω = 1.6, both priorities favored balanced KCI at α = .05. At n = 1,024 the point estimate at that threshold changed sign, with both intervals including zero. At n = 256, ω = 0.4 and α = .10, the [adjacency comparison](../../cv/README.md) favored balanced KCI over both GCM fits. The corresponding SHD intervals included zero for both fits and both tie priorities.

[All 72 paired comparisons](contrasts.csv) · [Scores and precision counts](fixed.csv) · [Node removal orders and per-search changes](trials.csv)

## How the rule changes collider decisions

For an unshielded triple A–B–C, the first recorded separator for A and C requests a collider if it excludes B. At every step, choose a vertex to remove and direct its remaining incident edges into it. Removing B first creates the collider. Removing A or C first prevents it.

The [algorithm](../../../../extension/resolved_orientation.py) chooses the vertex that contradicts the fewest still-undecided triples immediately. Each dropped collider and each added collider costs one. It uses the smallest observed node label in a tie, then repeats the analysis with the largest label first. It uses neither the true graph nor p-value magnitudes. All arrows run from later to earlier removals. We reconstruct the collider set of that DAG, verify the number of changed decisions and [check which directions are compelled](../../../../extension/frequency_orientation.py).

In the main example, balanced KCI originally requested both directions on 25.19 edges per graph. The primary rule dropped 51.79 collider declarations and added 2.15 per graph. Fixed GCM had 11.73 such edges, dropped 14.92 declarations and added 0.73. One edge can participate in several triples. The rule can also change decisions beyond the conflicting edges. It guarantees a valid CPDAG without guaranteeing a global minimum number of changes.

## Uncertainty and scope

We used 4,000 paired bootstrap draws of whole graphs within density, sharing graph indices across settings and both priorities. The intervals shown here use the maximum absolute standardized bootstrap deviation across all 72 SHD comparisons. The CSV also reports pointwise percentile intervals and recomputes pooled precision for each draw. We withhold intervals for constant draws or empty denominators.

This retrospective analysis uses 48 evaluation DAGs with 20 nodes and the same graph samples as the [frequency study](../../README.md). We chose the rule after observing earlier skeleton and collider results and fixed it before computing the resolved scores. Only empirical and balanced KCI entered this analysis. [Median KCI](../../settings/README.md) reached .893 adjacency F1 at n = 256, ω = 0.4 and α = .10. See [CPDAG error for all ten settings](../../settings/orientation/README.md) at n = 256. We did not measure median KCI at n = 1,024. These results describe one heuristic and two ways to settle ties. They do not establish a generally preferable orientation rule or CI test.

## Reproduction

Use the [single-CPU setup](../../../../docs/reproduction.md#fresh-trials-for-the-paired-studies) from the repository root. Supply the four archives together in the [paired replay directory](../../../../docs/reproduction.md#replay-paired-nulls-and-graph-searches). The [verification record](summary.json) pins the plan, code, original orientation results and archive digests.

- [frequency-v2.9.0.tar.gz](../../SHA256SUMS)
- [size-graph-v2.11.0.tar.gz](../../../paired-grid/cv/SHA256SUMS)
- [balanced-graph-v2.12.0.tar.gz](../../balanced/SHA256SUMS)
- [cv-graph-v2.13.0.tar.gz](../../nulls/SHA256SUMS)

The command checks the original traces, verifies all 2,688 CPDAGs and compares three CSVs and one JSON file byte for byte. Use a fresh output directory.

```bash
archives="$PWD/.runs/paired-replay/archives"
ci_trial extension.resolved_orientation "$archives" "$work/resolved" \
    --verify-dir results/frequency/orientation/resolved
```
