# CI tests on external fitted networks

We compare CI test configurations on 2,160 data sets simulated from nine published fitted models. Every model contributes 48 draws at each of five sample sizes from 100 to 2,000. The fixed-query comparison uses the original networks. PC-Stable uses an ancestral set of up to 12 variables per model and conditioning sets of size at most two. [Models and input files](../../extension/networks-data/README.md) · [Protocol](../../docs/protocol.md#external-fitted-networks)

| Data type | Networks | Original variables | CI test configurations per network |
| --- | --- | ---: | ---: |
| Continuous | ECOLI70, MAGIC-NIAB, ARTH150 | 44–107 | 4 |
| Categorical | CHILD, ALARM, INSURANCE | 20–37 | 5 |
| Mixed | HEALTHCARE, SANGIOVESE, MEHRA | 7–24 | 5 |

## Choosing a test for a new network

When the rules learned from the two other networks of the same data type, pilot PC-Stable selected tests with a mean adjacency F1 **2.44 points higher** than fixed-query selection. The advantage was 2.16 points with the halves swapped. Mixed networks accounted for the largest difference, 5.44 points in the primary split and 6.50 in the reverse split. When we selected tests using the earlier synthetic experiments, the two rules differed by 0.06 points on these networks.

| Selection source | Fixed queries | Pilot search | Uniform choice | Type-specific default | Pilot minus fixed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Other networks, primary split | 73.62 | 76.06 | 72.10 | 74.72 | +2.44 [2.06, 2.82] |
| Other networks, reverse split | 73.43 | 75.59 | 72.10 | 74.39 | +2.16 [1.83, 2.50] |
| Earlier development simulations | 74.80 | 74.75 | 72.10 | 74.56 | −0.06 [−0.38, 0.29] |

Values are adjacency F1 on a 0–100 scale, with equal weight for the 45 network and sample-size settings. Intervals hold the choices fixed. In the primary split the pilot advantage had a central 95% range of [1.21, 3.93] points with reselection. Pilot selection beat, tied, or lost to the type-specific default in 18, 17, and 10 settings. Its mean gain over that default was 1.34 points. The default uses Fisher Z, stratified G², or GFCM for continuous, categorical, or mixed data, respectively. [Contrasts and reselection ranges](transfer_overview.csv)

The summed training worker time was **10.5 times as large** for pilot search as for fixed queries in the primary split. This ratio covers two training networks and all candidate methods per target. It includes time spent on failed attempts and weights longer runs proportionally to their duration. The median training sum per network and sample-size setting was 98 seconds for fixed queries and 585 seconds for pilot search. Work across trials can overlap. [Training costs](selection-cost.csv)

[![Paired adjacency F1 differences by target network, sample size and selection source](selection.png)](transfer.csv)

At n = 100 on MEHRA, fixed queries selected FFCI and pilot searches selected MXM MM. Their F1 scores were 7.12 and 30.11 points, respectively, with all evaluation searches completing. On ALARM at n = 500, choices locked on the development simulations selected FFCI and DG-LRT, respectively. Their F1 scores were 71.37 and 95.37. FFCI completed 37 of 48 searches in that cell. These examples were selected after examining the results. [Cell-level choices](choices.csv)

## Calibration, failures, and search depth

| Data type | Native Type I error | Cross-fitted Type I error | Native power | Cross-fitted power |
| --- | ---: | ---: | ---: | ---: |
| Continuous | 5.70% | 5.05% | 34.35% | 33.57% |
| Categorical | 6.88% | 5.31% | 58.20% | 56.15% |
| Mixed | 11.85% | 5.28% | 57.00% | 50.14% |

These means give equal weight to each network, sample size, and method within the data type. Rates condition on valid p-values and the fixed mixture of queries. We estimate the calibration cutoff from reference nulls on one half of each network's draws and evaluate it on the other half. [Calibration by configuration and split](calibration.csv)

The run produced **203,467 of 203,520** scheduled p-values and **9,946 of 10,080** scheduled graph searches completed. FFCI returned invalid numerical p-values in some ALARM and INSURANCE runs and reached the time limit in 10 searches. MXM search failures on MEHRA included the multinomial weight limit discussed below. [Failure details](failures.csv)

The depth-two graph oracle returned the fitted skeleton on seven ancestral subsets. It kept 20 extra edges on SANGIOVESE and five on MEHRA, for adjacency F1 of 75.00 and 84.85. The [oracle and fitted graph scores](oracle.csv) give separate reference points for the same search depth.

## Read the results

| Question | File |
| --- | --- |
| How did a specific test perform on one network? | [Method and sample size](methods.csv) |
| How do tests compare on identical samples? | [Paired differences from type-specific defaults and GFCM](paired.csv) |
| What changes with conditioning order, constant columns and sparse levels? | [Query strata](strata.csv) |
| How did empirical calibration affect power and Type I error? | [Calibration on held-out draws](calibration.csv) |
| How much does the choice rule matter for a new network? | [Selection results by source and size](transfer.csv) · [Means by data type](transfer_overview.csv) · [Selected methods](choices.csv) |
| How much work does choosing a test take? | [Training costs of fixed-query and pilot-search selection](selection-cost.csv) |
| What graph can PC-Stable recover at depth two using d-separation? | [Graph and oracle references](oracle.csv) |

The Type I error and power columns in the method table condition on a valid answer. Bounds account for failed queries. The `balanced` score gives a failed query zero credit. Graph F1 in the transfer tables gives a failed search zero credit. The method table also reports F1 among completed searches and warm times and memory. RSS is a worker lifetime peak, and CPU and RSS may be unavailable for an interrupted worker.

The test choices in the development comparison were [fixed from earlier simulations](development-choices.json). In the primary leave-one-network-out comparison, each of the other two networks in a data type contributes its even draws for choosing a test and the target contributes its odd draws for evaluation. `odd_to_even` reverses these halves. The 95% intervals condition on the chosen networks and sample sizes. The reselection range repeats test selection as well as evaluation within each bootstrap resample.

The continuous networks are all linear Gaussian. Results on other continuous distributions are available in the [standalone suites](../README.md). Network parameters provide population simulation models. Using the original observational records or assessing latent-variable discovery on external models would require separate designs.

## A resource limit in MXM

On MEHRA at n = 2,000, the query between Zone and Year given Hour required 1,364 weights for a multinomial fit. The original call reached the `nnet` default limit of 1,000. On the same draw, raising the limit to 5,000 returned p = 0.02084 in 4.8 seconds. The comparison tables score the original configuration. [Single-query replay](mxm-weight-limit.json) · [Replay code](../../extension/replay_mxm_limit.py) · [nnet documentation](https://stat.ethz.ch/R-manual/R-devel/library/nnet/html/nnet.html)

[Reproduce the run](../../docs/reproduction.md#external-fitted-networks) · [Run receipt](summary.json) · [Independent data and table checks](checks.json) · [Back to all results](../README.md)
