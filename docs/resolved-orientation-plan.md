# Resolving conflicting collider decisions on the recorded skeletons

This retrospective comparison follows the [strict orientation analysis](../results/frequency/orientation/README.md). Its disagreement counts and the earlier adjacency and collider scores are known. We fix the rule below before computing the new CPDAG scores. The question is whether the adjacency comparison persists when the procedure must return a coherent equivalence class. The main example is balanced KCI minus fixed kernel ridge GCM at n = 1,024, ω = 1.6 and α = .10.

## Inputs and scope

Replay the [same four archives](../results/frequency/orientation/summary.json) and the same 1,344 searches. Use 48 evaluation DAGs, 20 nodes, frequencies 0.4 and 1.6, α = .05 and .10, and sample sizes 256 and 1,024. Include both KCI settings and fixed GCM throughout and cross-validated GCM at n = 256. Verify the original first separating sets, skeletons and collider declarations. Keep every skeleton unchanged. Make no CI calls and use no generating graph, test identity, sample value or p-value magnitude to resolve conflicts.

## Greedy sink elimination

Treat every unshielded triple A–B–C in the final skeleton as one binary decision. Request a collider exactly when B is absent from the first recorded separator of A and C. The first vertex removed from a triple determines the orientation decision on that triple. Removing B first produces a collider. Removing A or C first precludes it.

1. Start with all vertices and all unshielded triples active.
2. For each remaining vertex, count how many active triple decisions would be contradicted by removing it next. Charge one for each requested collider lost and one for each new collider created.
3. Remove a vertex with minimum immediate cost, choosing the smallest observed node label in a tie. Direct every remaining edge incident to that vertex into it. Retire the triples containing it. Repeat until no vertices remain.
4. Recompute the complete set of unshielded colliders from this DAG. Check that the accumulated cost equals the number of changed decisions. Use the [existing orientation checks](../extension/frequency_orientation.py) to compute and verify the completed partially directed acyclic graph (CPDAG) from the same skeleton and the new collider set.

All arrows run from later to earlier removals. Thus cycles are impossible. If the original decisions admit a DAG, some sink has zero cost. Removing any zero-cost vertex leaves a feasible instance because restricting a feasible DAG to the remaining vertices preserves all remaining decisions. Check that the eight previously valid CPDAGs are identical under each tie priority. Reject any incomplete replay or invalid output.

This is a benchmark heuristic for inconsistent inputs. It does not guarantee the fewest changed decisions globally. For sensitivity, repeat the same rule with the largest label first in a tie. Report both results and count how often the CPDAG changes. These priorities only probe one source of variability. Neither result will select a rule or alter the original scores.

## Outcomes and uncertainty

Compare each estimated CPDAG with the CPDAG of its generating DAG. Structural Hamming distance (SHD) counts one edit for every unordered pair with a different edge state. Missing and extra adjacencies, reversals and directed versus undirected mismatches each cost one. Give every graph equal weight. Report the skeleton and orientation contributions separately. Negative paired differences favor the left procedure.

Report mean opposing edges before resolution, collider declarations lost and added, and collider F1 before and after resolution. Pool precision numerators and denominators across graphs. For adjacencies and unshielded colliders use the corresponding true sets. For directed edges require the same compelled direction in the true CPDAG. A directed estimate of a reversible edge counts as incorrect. Withhold a precision estimate for an empty denominator.

Use 4,000 paired bootstrap resamples of whole graphs within density with identical draws across procedures, frequencies, thresholds, sample sizes and tie priorities. Compute pointwise percentile intervals for paired differences, recomputing pooled precision within each draw. Withhold intervals for constant draws or any empty denominator. For the 36 paired SHD differences under each priority, take the maximum absolute standardized bootstrap deviation across all 72 comparisons to form approximate simultaneous 95% intervals. These intervals condition on the study and the chosen rule. They cannot establish a generally preferred orientation policy or test.
