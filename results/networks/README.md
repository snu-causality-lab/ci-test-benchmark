# CI tests on nine external fitted networks

Compare conditional independence (CI) tests on 2,160 datasets simulated from published Bayesian network models. Each network contributes 48 draws per sample size at 100, 250, 500, 1,000, and 2,000 observations. Standalone queries use the full networks. PC-Stable uses up to 12 ancestral variables per network and conditioning sets of size at most two. [Network sources](../../extension/networks-data/README.md) · [Protocol](../../docs/protocol.md#external-fitted-networks)

[Compare individual tests](#compare-tests-by-network) · [Test selection and cost](#test-selection-for-pc-stable-on-held-out-networks) · [Calibration and failures](#calibration-failures-and-search-depth) · [Reproduce](../../docs/reproduction.md#external-fitted-networks)

[Did conditioning block a path?](adjustment/README.md) In 24 of 92 fixed null questions, the endpoints were marginally d-connected. The comparison separates these queries from marginally d-separated ones and tests the same endpoints without adjustment.

## Compare tests by network

| Data type | Networks | Original variables | Test configurations per network |
| --- | --- | ---: | ---: |
| Continuous (linear Gaussian) | ECOLI70, MAGIC-NIAB, ARTH150 | 44–107 | 4 |
| Categorical | CHILD, ALARM, INSURANCE | 20–37 | 5 |
| Mixed | HEALTHCARE, SANGIOVESE, MEHRA | 7–24 | 5 |

In the [per-test results](methods.csv), filter to one `case` and `n` (for example, `alarm` and `500`) and compare the rows for each `method`. Rates and F1 are fractions in the CSVs. The [method profiles](../../docs/ci-tests/README.md) explain the settings and working assumptions behind each configuration.

| What to compare | Columns in the per-test results |
| --- | --- |
| Type I error and power | `type_i_success` and `power_success` at nominal 5%, among valid answers. Check `failure_rate`. The `type_i_missing_low` and `type_i_missing_high` columns bound the rate over all scheduled null queries. The corresponding `power_missing_low` and `power_missing_high` columns bound power. |
| PC-Stable adjacency | `adj_f1` gives a failed search zero credit. `adj_f1_success` averages completed searches. Check `completed_search` out of `scheduled_search`. |
| Runtime and memory | `fixed_warm_wall_p50_s` times the fixed query bank and `search_warm_wall_p50_s` times a PC-Stable search. The corresponding `*_max_rss_mib` columns report peak worker memory and can include an earlier phase. |

[Paired comparisons with the type-specific defaults and GFCM](paired.csv) · [Results by conditioning order, constant columns, and absent levels](strata.csv) · [Calibration under both rules](rank-calibration/README.md) · [Failure details](failures.csv)

<a id="choosing-a-test-for-a-new-network"></a>

## Test selection for PC-Stable on held-out networks

[How far each rule trailed the best observed test](regret/README.md) includes sensitivity to the choice of queries and the origins of the three comparators.

Both rules select a CI test using labeled training simulations. The fixed-query rule ranks tests by balanced accuracy on shared CI queries. The pilot rule ranks tests by adjacency F1 in PC-Stable searches. In the primary comparison, even-numbered draws from two networks of the same type select the test, and odd-numbered draws from the third evaluate it. The reverse split swaps these halves. The development comparison [fixes choices on earlier simulations](development-choices.json).

[Selected tests by target and sample size](choices.csv) · [Paired F1 differences](transfer.csv) · [Means by data type](transfer_overview.csv) · [Training costs](selection-cost.csv)

With the full archived training split from the other networks, pilot selection gained **2.44 mean adjacency F1 points** over fixed-query selection and used **10.5 times the summed training worker time**. The gain was 2.16 points with the halves swapped. Mixed networks accounted for the largest difference, 5.44 points in the primary split and 6.50 in the reverse split. With choices from earlier development simulations, the two rules differed by 0.06 points.

| Selection source | Fixed queries | Pilot search | Uniform choice | Type-specific default | Pilot minus fixed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Other networks, primary split | 73.62 | 76.06 | 72.10 | 74.72 | +2.44 [2.06, 2.82] |
| Other networks, reverse split | 73.43 | 75.59 | 72.10 | 74.39 | +2.16 [1.83, 2.50] |
| Earlier development simulations | 74.80 | 74.75 | 72.10 | 74.56 | −0.06 [−0.38, 0.29] |

**Which target accounts for the loss?** Average fixed-query performance trailed the type-specific default by 1.10 and 0.96 points in the two splits. On HEALTHCARE the differences were −8.54 and −10.73. Even using labeled training draws from HEALTHCARE itself gave −9.10 and −11.90 there. On the eight other targets the averages were −0.17 and +0.26 with peer training and +1.31 and +1.11 with target training. All four intervals there include zero with reselection. [Training sources and all omissions](local/README.md) · [Replacing the queries on HEALTHCARE](healthcare-bank/README.md) · [Original comparisons](transfer_overview.csv)

Values are adjacency F1 on a 0–100 scale, with equal weight for the 45 network and sample-size settings. Uniform choice gives every eligible test equal probability. Intervals hold the choices fixed and condition on these networks and sample sizes. Repeating test selection in each bootstrap sample gave a central 95% range of [1.21, 3.93] points for the primary pilot advantage. Pilot selection beat, tied, or lost to the type-specific default in 18, 17, and 10 settings. Its mean gain over that default was 1.34 points. **Four comparisons account for more than the full gain.** On the other 41 comparisons pilot selection trailed the default by 0.51 and 0.58 points. [Results by sample size and five mixed comparators](by-size/README.md) The default uses Fisher Z, stratified G², or GFCM for continuous, categorical, or mixed data, respectively. [Contrasts and reselection ranges](transfer_overview.csv)

The 10.5× ratio uses total worker seconds across all 45 target settings in the primary split, including both source networks, all candidate methods, and failed attempts. The median per-setting cost was 98 worker seconds for fixed queries and 585 for pilot search. Work across trials can overlap. [Training costs](selection-cost.csv)

[![Paired adjacency F1 differences by target network, sample size, and selection source](selection.png)](selection.png)

The top row uses choices from the development simulations. The bottom row uses choices from the other external networks in the primary split. Blue cells favor the first rule in each comparison and red cells favor the second.

At n = 100 on MEHRA, fixed queries selected FFCI and pilot searches selected MXM MM. Their F1 scores were 7.12 and 30.11 points, respectively, with all evaluation searches completing. On ALARM at n = 500, choices locked on the development simulations selected FFCI and DG-LRT, respectively. Their F1 scores were 71.37 and 95.37. FFCI completed 37 of 48 searches in that cell. These examples were selected after examining the results. [Cell-level choices](choices.csv)

### Selection with a shared recorded training-time limit

We replayed selection at the fixed-query rule's recorded training-time ceiling within each target and split. The capped pilot averaged **+1.45 / +2.03** adjacency F1 points over fixed queries in the primary and reverse splits, respectively. Its differences from the type-specific default were **+0.35 / +1.07**. The primary conditional interval for the default contrast was [−0.03, +0.71]. On the seven networks where the depth-two oracle recovers the generating skeleton, the capped pilot averaged **−1.17 / −0.84** points relative to the default. [Replay protocol, costs, and outcomes](budget-replay/README.md)

For MEHRA at 100 observations, a [bank drawn from source oracle PC-Stable queries](matched-bank/README.md) also selected FFCI within the recorded time limit. The pilot's advantage was 22.99 points at the nominal cutoff. When we kept both choices fixed and reran PC-Stable with cutoffs estimated from separate labeled MEHRA draws, the difference fell to **18.98 points**. This check requires information about the target network that the original selection rules did not use. [Paired cutoff comparison](mehra-cutoffs/README.md)

### Sensitivity to the graph target

The pilot's gain over fixed queries was concentrated in two networks where the depth-two oracle retains extra edges relative to the generating skeleton. Holding the selected methods fixed, we regrouped the archived contrasts by whether the oracle recovered that skeleton. Each network contributes five sample sizes.

| Network group | Networks | Pilot − fixed queries | Pilot − type-specific default |
| --- | ---: | ---: | ---: |
| All fitted networks | 9 | +2.44 / +2.16 | +1.34 / +1.20 |
| Oracle recovers the generating skeleton | 7 | +1.08 / +0.65 | −0.60 / −0.68 |
| Oracle retains extra edges | 2 | +7.19 / +7.42 | +8.13 / +7.77 |

Each cell gives adjacency F1 points for the primary and reverse split, respectively. Scoring against the depth-two oracle skeleton across all nine networks also favors the pilot by 2.00 / 1.70 points over fixed queries and 1.03 / 0.91 points over the default. The seven-network group includes all six continuous and categorical networks, plus HEALTHCARE. The strata therefore vary in composition as well as oracle recovery. [Cell-level contrasts](transfer.csv) · [Choice scores against both targets](choices.csv) · [Oracle results](oracle.csv)

## Calibration, failures, and search depth

The [comparison guide](../../docs/ci-tests/README.md) uses inclusive ranks. The table below preserves the original cross-fitted estimates with fractional rejection at the boundary. Changing the rule reduced shared mixed-data coverage from 13 to 11 of 15 conditions. [Which conditions changed and why](rank-calibration/README.md)

| Data type | Native Type I error | Cross-fitted Type I error | Native power | Cross-fitted power |
| --- | ---: | ---: | ---: | ---: |
| Continuous | 5.70% | 5.05% | 34.35% | 33.57% |
| Categorical | 6.88% | 5.31% | 58.20% | 56.15% |
| Mixed | 11.85% | 5.28% | 57.00% | 50.14% |

These means give equal weight to each network, sample size, and method within the data type. Rates condition on valid p-values and the fixed mixture of queries. We estimate the calibration cutoff from reference nulls on one half of each network's draws and evaluate it on the other half. Filter the calibration table to `split = cross_fitted` to see the pooled held-out estimates. [Calibration by configuration and split](calibration.csv)

The benchmark returned valid p-values for **203,467 of 203,520** scheduled queries and completed **9,946 of 10,080** scheduled graph searches. FFCI returned invalid numerical p-values in some ALARM and INSURANCE runs and reached the time limit in 10 searches. MXM search failures on MEHRA included the multinomial weight limit discussed below. [Failure details](failures.csv)

The depth-two graph oracle returned the fitted skeleton on seven ancestral subsets. It kept 20 extra edges on SANGIOVESE and five on MEHRA, for adjacency F1 of 75.00 and 84.85. The [oracle and fitted graph scores](oracle.csv) give separate reference points for the same search depth.

The [standalone studies](../README.md#test-accuracy-and-cost) cover nonlinear continuous designs. The [discovery studies](../README.md#fci-with-latent-variables) report FCI results with latent variables.

## A resource limit in MXM

On MEHRA at n = 2,000, the query between Zone and Year given Hour required 1,364 weights for a multinomial fit. The original call reached the `nnet` default limit of 1,000. On the same draw, raising the limit to 5,000 returned p = 0.02084 in 4.8 seconds. The comparison tables score the original configuration. [Single-query replay](mxm-weight-limit.json) · [Replay code](../../extension/replay_mxm_limit.py) · [nnet documentation](https://stat.ethz.ch/R-manual/R-devel/library/nnet/html/nnet.html)

[Reproduce the run](../../docs/reproduction.md#external-fitted-networks) · [Run receipt](summary.json) · [Independent data and table checks](checks.json) · [Back to all results](../README.md)
