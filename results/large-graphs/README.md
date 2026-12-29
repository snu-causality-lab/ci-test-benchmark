# CI tests and orientation on 20–100 variables

The [paired 20-variable graph study](../nonlinear-graphs/README.md) changes the structural equations themselves and varies the testing threshold. This study changes the measurement scale of continuous Gaussian variables.

This experiment asks whether a CI test chosen for skeleton recovery also finds the right unshielded colliders. PC-Stable searches use 500 observations per DAG, a nominal 5% threshold and a maximum conditioning order of two or three. The [frozen design](../../suites/large-graphs.json) covers 36 new DAGs with 20, 50 or 100 observed variables. Every method and depth in a panel uses exactly the same sample.

[Held-out recovery](recovery.csv) · [Selection and regret](selection.csv) · [Depth changes](depth.csv) · [Density strata](density.csv) · [Graph oracles](oracles.csv) · [All searches](trials.csv)

## What changed with the test and the search depth?

All **576 searches** completed. The [ordered traces](../../docs/reproduction.md#replay-the-second-release) contain 6,222,636 CI calls. We replayed the search decisions and separately recomputed 4,032 individual answers. The following means use the same eight held-out 100-node DAGs at maximum order three.

| Observations | Test | Adjacency F1 | Unshielded collider F1 |
| --- | --- | ---: | ---: |
| Gaussian | Fisher Z | 0.925 | 0.557 |
| Gaussian | Normal-score Fisher Z | 0.927 | 0.567 |
| Monotone | Fisher Z | 0.803 | 0.310 |
| Monotone | OLS GCM | 0.834 | 0.357 |
| Monotone | Normal-score Fisher Z | 0.927 | 0.567 |
| Binary | Stratified G² | 0.929 | 0.375 |
| Binary | Stratified Pearson χ² | 0.929 | 0.376 |

On the monotone data, normal scores increased F1 relative to raw Fisher Z by 0.124 for adjacencies (paired 95% interval 0.107 to 0.141) and 0.256 for colliders (0.227 to 0.284). The transformation preserves ranks by construction. On Gaussian data, both intervals for this comparison include zero.

Training on adjacency F1 and training on collider F1 selected different tests in 4 of 18 combinations of model, size and depth. For example, on 100-node Gaussian graphs at order three, training on collider F1 picked raw Fisher Z, while training on adjacency F1 picked normal-score Fisher Z. The latter had slightly higher held-out means for both outcomes. The small training set limits what these differences establish.

The maximum search order matters even with exact CI answers. All 36 DAGs lose at least one separation at order two. At order three the oracle recovered every skeleton and unshielded collider. For raw Fisher Z on the 100-node Gaussian samples, moving from two to three raised mean adjacency F1 by only 0.0023 (0.0005 to 0.0052) and collider F1 by 0.0074 (0.0018 to 0.0143).

## Which assumptions are being tested?

| Observations | Methods | How to interpret the comparison |
| --- | --- | --- |
| Linear Gaussian | Fisher Z, OLS GCM, normal-score Fisher Z | Raw partial correlation and linear conditional means fit this design. Normal scores estimate an additional marginal transform. |
| Strictly monotone transforms | Same three tests | We transform the Gaussian observations column by column. The graph and CI relations stay fixed. Raw linear conditional mean models may be misspecified. Ranking each column gives the same normal scores in both continuous panels. |
| Binary logistic | Stratified G² and stratified Pearson χ² | Within each observed conditioning stratum we test a two-by-two table. The chi-square approximations can deteriorate when strata are sparse. |

The Gaussian equations have unit noise variance and independent random coefficient signs. Alternating columns receive the transforms `x + 0.8 x³` and `asinh(2.5 x)`. Normal scores use the inverse standard normal CDF at `(rank − 0.5)/500`. Binary logistic equations use the same edge coefficients scaled by 1.1, parents coded as −1 or +1, and independent uniform draws. The binary sample is separate from the Gaussian sample.

## Why compare depths two and three?

The DAGs have five layers. Each pair of successive layers starts with three disjoint random matchings, retaining edges with probability 0.40 or 0.70. We replace the outgoing edges of one root and the incoming edges of one third-layer child to create three parallel two-edge paths between them. Node labels are then permuted. Degree and path structure are constrained by design.

The root and child have no edge between them, but separating them requires all three middle nodes. Order two must leave a spurious edge even with perfect CI answers. At order three every nonadjacent pair has an available parent separator. For each DAG we check that the d-separation oracle reproduces the generating skeleton and all unshielded colliders at order three. We compare selected oracle answers with an independent ancestral moral graph calculation. The target is the generating DAG's skeleton and unshielded colliders throughout.

## Selecting a test on training graphs

Each graph size contributes four training DAGs and eight disjoint evaluation DAGs, split equally across the two densities. Each DAG supplies one sample per model. For each size, observation model and depth, the two selection rules maximize mean training adjacency F1 or mean training collider F1. Ties follow the manifest's method order. Defaults are Fisher Z and stratified G². The choices use labeled simulations from matching graph designs. The experiment measures transfer to new graphs within those designs.

Scores use a 0–1 scale. The first separating set in lexicographic order determines whether an unshielded triple is a collider. These scores evaluate the initial collider decisions before any further orientation or conflict resolution. A failed search receives zero F1. Precision and recall use defined values from completed searches and include their denominators. Regret subtracts the chosen score from the best score on each evaluation sample, a retrospective upper bound. Intervals resample held-out DAGs in pairs across methods and depths within each density 2,000 times. They condition on the four training DAGs and choices. Eight evaluation DAGs per size limit precision.

## Reproduce the numbers

From the repository root, the following command checks the published file hashes and reconstructs all four comparison tables from individual search scores.

```bash
python -m extension.large_graphs_summary suites/large-graphs.json results/large-graphs
```

To generate the full traces, set `$work` to a writable directory and run one array task per index from 0 through 35. Use the core Python environment with BLAS and OpenMP limited to one thread and a single CPU per process.

```bash
python extension/one_cpu.py -m extension.large_graphs run suites/large-graphs.json \
  "$work/lg-raw" "$SLURM_ARRAY_TASK_ID"
```

After every shard completes, use a fresh result directory. Verification uses one process by default. Set `CI_GRAPH_VERIFY_WORKERS=8` inside an eight-CPU allocation to verify independent shards concurrently. The timed searches use one CPU each.

```bash
python -m extension.large_graphs summarize suites/large-graphs.json \
  "$work/lg-raw" "$work/lg-results"
```

Timing includes test preparation, queries, skeleton search and collider extraction in a fresh child process. It excludes sample generation, process startup, oracle checks and trace serialization. Peak RSS includes inherited process memory. The continuous implementations cache a Gram matrix and the binary tests use contingency counts encoded in bits. These timings apply to the search implementations here. The verifier reconstructs completed searches and separators from ordered p-values and checks the first and last answer at each nonempty order against the original adapters or SciPy's contingency test.

[Run and table hashes](receipt.json) · [Runner](../../extension/large_graphs.py) · [Verification and summaries](../../extension/large_graphs_summary.py) · [Smaller graph experiments](../discovery/README.md)
