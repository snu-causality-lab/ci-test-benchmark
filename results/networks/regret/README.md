# How close did each rule come to the best observed CI test?

**Pilot searches came closest on average.** [Four small-sample cells](../by-size/README.md) account for more than the entire average gain over the defaults. Their mean shortfall was 1.95 and 2.30 adjacency F1 points across the two splits. The default trailed by 3.29 and 3.49 points. On HEALTHCARE, however, the default GFCM led in nine of ten comparisons, leaving almost no room for improvement. On MEHRA the same default trailed by 12.87 and 15.07 points.

[All choices by sample size](cells.csv) · [Resampling by network](overview.csv) · [Replacing the HEALTHCARE queries](healthcare.csv) · [Run record](summary.json)

## Shortfall from the best observed test

For each target, sample size and split, we found the highest mean adjacency F1 over the 24 evaluation searches per test. **Regret** is that maximum minus the rule's score. The maximum uses evaluation outcomes and can be optimistic. We use it only as a retrospective comparison.

Each entry gives mean regret in points on a 0–100 scale, first training on even draws and then on odd draws. **Lower is better.** Each network has five equally weighted sample sizes. The splits reuse the same 48 draws.

| Target | Default | Local queries | Peer queries | Peer pilot |
| --- | ---: | ---: | ---: | ---: |
| ECOLI70 | 0.12 / 0.22 | 0.57 / 1.40 | 0.16 / 0.09 | 0.18 / 0.02 |
| MAGIC-NIAB | 1.40 / 1.18 | 1.67 / 1.26 | 1.64 / 2.18 | 0.66 / 1.90 |
| ARTH150 | 0.13 / 0.07 | 0.21 / 0.54 | 0.08 / 0.12 | 0.66 / 0.92 |
| CHILD | 2.34 / 3.04 | 1.23 / 1.20 | 2.75 / 0.51 | 0.00 / 0.22 |
| ALARM | 3.12 / 2.81 | 3.31 / 0.00 | 5.81 / 1.63 | 3.21 / 2.36 |
| INSURANCE | 1.96 / 2.30 | 1.56 / 1.86 | 1.84 / 3.72 | 1.93 / 2.92 |
| HEALTHCARE | 0.10 / 0.00 | 9.20 / 11.90 | 8.64 / 10.73 | 6.70 / 6.07 |
| SANGIOVESE | 7.58 / 6.75 | 2.04 / 2.87 | 5.98 / 5.31 | 1.89 / 1.68 |
| MEHRA | 12.87 / 15.07 | 8.44 / 13.43 | 12.60 / 15.81 | 2.30 / 4.60 |
| **All nine** | **3.29 / 3.49** | **3.14 / 3.83** | **4.39 / 4.46** | **1.95 / 2.30** |

Local and peer rules maximize balanced accuracy on fixed CI queries. Local training uses 24 labeled draws from the target. Peer training uses 24 from each of the two other networks of the same type. The pilot uses those peers' PC-Stable adjacency F1 and took [10.5 times the training worker time](../README.md#test-selection-for-pc-stable-on-held-out-networks) of peer queries on the primary split. Tied choices receive equal weight. Failed queries and searches earn zero credit.

The defaults are Fisher Z for continuous data, asymptotic stratified G² for categorical data and GFCM for mixed data. An [earlier simulation study](https://github.com/snu-causality-lab/ci-test-benchmark/blob/0d44da75e36f12bc7272ca8abe3964cc6ca8f71c/suites/transfer.json#L9) used GFCM as a reference. The [three defaults](https://github.com/snu-causality-lab/ci-test-benchmark/blob/43a23bc2b5a9837fa1409eb7848f5de63f67e2ab/extension/summarize_networks.py#L15-L19) first appeared in Git alongside the network results. The history cannot establish when we chose them relative to inspecting those results.

## How much do the queries matter?

**Both fixed-query rules could fall on either side of the default when we varied the queries.** Entries below give the observed mean F1 difference from the default and the central 95% of 2,000 paired resamples, in points. Positive values favor selection.

| Rule and training half | Observed | Queries only | Queries and draws |
| --- | ---: | ---: | ---: |
| Local, even | +0.15 | [−2.63, +0.71] | [−3.10, +0.45] |
| Local, odd | −0.33 | [−2.35, +0.50] | [−2.94, +0.29] |
| Peer, even | −1.10 | [−2.92, +0.08] | [−3.24, +0.21] |
| Peer, odd | −0.96 | [−2.88, +0.16] | [−3.31, +0.09] |

We sampled query positions with replacement within each network and truth class. We reused each set across tests, sample sizes, draws and both splits. Joint resampling also varied draws within network, sample size and split half. We repeated selection and recomputed the best observed score each time. The [draws-only comparison](../local/README.md) holds queries fixed. The ranges describe sensitivity within the original query sets, which contain only 4–12 queries per class. They cannot estimate variation across new networks.

A separate check replaced only the HEALTHCARE queries with [2,000 sets of 16 oracle queries](../healthcare-bank/subsets/README.md) matched by class and conditioning order. Holding the other eight targets fixed, the local rule's mean difference from the default rose to **+0.84 / +0.57** points. This comparison uses the generating graph.

## Reproduction

Run from the repository root in the [recorded environment](../../../docs/reproduction.md#install-the-recorded-backends). The [script](../../../extension/network_regret.py) checks the v2.0.0 query records against v2.5.0 counts and reproduces 360 earlier choices without new CI calls.

```bash
set -eu
work=$(mktemp -d)
base=https://github.com/snu-causality-lab/ci-test-benchmark/releases/download
curl -fL "$base/v2.0.0/ci-test-benchmark-v2.0.0.tar.gz" -o "$work/trials.tar.gz"
tar -xOzf "$work/trials.tar.gz" queries.json.gz > "$work/queries.json.gz"
curl -fL "$base/v2.5.0/network-scores-v2.5.0.csv.gz" -o "$work/scores.csv.gz"
python -m extension.network_regret "$work/queries.json.gz" "$work/scores.csv.gz" "$work/regret"
for file in cells.csv overview.csv healthcare.csv summary.json
do
    cmp "$work/regret/$file" "results/networks/regret/$file"
done
```
