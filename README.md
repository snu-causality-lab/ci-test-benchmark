# Conditional independence test benchmark

Compare conditional independence (CI) tests on **the same data**. Start with the types of X, Y and Z. Check how often a test returns an answer and rejects true nulls before comparing power, runtime or memory. The benchmark covers **38 configurations**. Each study runs a subset.

[Choose a test](docs/methods.md#choose-a-ci-test) · [Compare configurations](docs/ci-tests/README.md#compare-configurations) · [Detailed results](EVIDENCE.md) · [All studies](results/README.md) · [Quickstart](docs/reproduction.md#quickstart)

## Results at a glance

[![Four scenarios, each with native Type I error at 5%, Type I error after calibration and power after calibration](docs/figures/typed-overview.png)](docs/figures/typed-mixed.png)

Read each triplet from left to right. The first column uses the test’s own p-values at 5%. The next two use a cutoff estimated on 100 **separate, matched null simulations**. Each estimate uses up to 160 evaluation nulls or 80 alternatives. Matching null simulations may be unavailable for your data. [All seven scenarios, counts and failures](results/typed-mixed/accuracy/README.md) · [Figure guide](docs/figures/README.md)

**Why is power zero on the sawtooth data?** FFCI and MRCIT each rejected 160/160 nulls before calibration. After calibration, ties at their p-value floors blocked every rejection. [Backend checks](results/typed-mixed/README.md)

## Find results for your data

| Your question | Start here |
| --- | --- |
| Continuous endpoints | [Gaussian and nonlinear cases](docs/ci-tests/README.md#continuous-inputs) · [High dimensions](results/high-dimensional/README.md) · [Tail and sign-changing dependence](results/extension-accuracy/accuracy/README.md) |
| Binary or categorical variables | [Shared nulls](docs/ci-tests/README.md#categorical-inputs) · [Dense and sparse strata](results/extension-categorical/accuracy/README.md) |
| Mixed or ordinal inputs | [Match endpoint and covariate types](docs/methods.md#mixed-data) · [Rare categories at fixed n](results/rare-categories/README.md) · [Published generators](results/mixed-replay/README.md) |
| Many CI queries or limited resources | [CPU, elapsed time and peak memory](results/README.md#time-and-memory) · [Scaling to 50,000 rows](results/budget-scale/README.md) |
| Learning a graph | [PC-Stable and FCI](results/README.md#causal-discovery) · [Orientation errors](results/frequency/settings/orientation/README.md) · [Nine fitted networks](results/networks/README.md) |

## Can a 5% rejection rate hide poor adjustment?

**Yes.** In [2,000 new pairs](results/paired-grid/cv/fresh/README.md), kernel ridge GCM with cross-validation rejected 5.35% of true nulls under near cancellation and 17.15% under reinforcement. We changed one sign in a linear Gaussian model with 50 covariates. [Holding the selected penalty fixed within each pair](results/paired-grid/cv/fresh/swap/README.md) preserved the increase.

## When both endpoints share a nonlinear parent

**The power ordering reversed on fresh data.** After independent null calibration, kernel ridge GCM .0001 exceeded median KCI by 8.2 and 18.4 percentage points for correlated innovations. It trailed by 37.8 and 45.4 points for nonlinear direct effects. Attained Type I error was 5.8% and 5.9%, respectively. Both the shape and strength of dependence changed.

[![Calibrated power differences with simultaneous intervals in the original and replication samples](results/shared-parent/repeat/power.svg)](results/shared-parent/repeat/README.md)

[Replication and paired intervals](results/shared-parent/repeat/README.md) · [Original 24 settings](EVIDENCE.md#when-both-endpoints-share-a-nonlinear-parent) · [Weighted GCM](results/shared-parent/weighted/README.md) · [What ties change for the CRT](results/shared-parent/ties/README.md)

## What happens when a test fails?

On 500 mixed-data null samples at n = 160, the analytic MixCIT reference failed 12 times with uniform categories and 299 times with rare categories. [Compare six settings and bounds for missing answers](results/rare-categories/README.md).

## Which hyperparameters did we vary?

[Five methods share four settings each](results/sensitivity/coverage.md). We varied GCM ridge penalties, RCIT and RCoT feature counts, local CRT neighborhoods and KCI bandwidths. Of 25 method pages, four more cover narrower checks, 13 lack a controlled tuning comparison and three describe fixed procedures. KCI also has a 40-setting study. Compare [equal development samples](results/equal-tuning/README.md) and [equal CPU budgets](results/budget-scale/README.md) separately.

## Causal discovery and test selection

**A strong marginal screen can change the conclusion.** On 48 graphs with 1,024 observations, stopping after HSIC at .05 gave mean adjacency F1 of .6540. Continuing with RCoT using 100 features gave .9247. [Choosing the HSIC threshold on 24 labeled training graphs](results/frequency/large-rcot/selected/README.md) gave .9459 with numerical zeros alone and .9171 on the original positive grid. [Computing the upper tail directly](results/frequency/large-rcot/tail/README.md) removed all 2,291 numerical zeros without changing a decision on that positive grid. Extending the positive grid gave .9454. This is a retrospective comparison on one graph model.

The [nine fitted networks](results/networks/README.md) use simulated observations. Their continuous models are linear Gaussian. The experiments did not establish a reliable rule for choosing a test on a new network. [Graph results and limitations](EVIDENCE.md#causal-discovery-and-test-selection)

## Reproduce or contribute

[Generators and sources](docs/data.md) · [Protocol](docs/protocol.md) · [Implementation checks](docs/implementation.md) · [Add a test](docs/add-a-test.md) · [Release replays](docs/reproduction.md) · [Follow-up studies](docs/followups.md)

The current research checkout includes follow-up results beyond the release cited below. Four new trial archives remain on the compute cluster. The checkout includes their designs, runners, aggregate tables and verification records.

The SNU Causality Lab led this project and used an AI-driven workflow for development, experiments, and implementation checks.

## Citation

SNU Causality Lab (2026). *Conditional independence test benchmark*, [version 2.19.0](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.19.0). [Citation metadata](CITATION.cff) · [Original test papers](docs/literature.md) · [Data sources](docs/data.md)

## License

The benchmark's code and documentation are available under the MIT License. [License text](LICENSE)

The [Palmer penguins covariates](extension/challenge-data/README.md) are available under CC0. Upstream software retains its own license terms.

The optional `--with-sdcit` installation downloads Blossom V 2.05 separately. Its upstream license limits use to evaluation and noncommercial research and prohibits public redistribution of the code or its derivatives. [Blossom V distribution and license](https://pub.ista.ac.at/~vnk/software.html)
