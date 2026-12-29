# What happens if a test ignores the mixed covariates?

We added this comparison after inspecting the original [mixed panel](../results/challenge-v2/README.md). The [plan](../suites/mixed-marginal.json) uses cases 14–16 from the [standalone study](../suites/challenge-v2.json). Each case has 240 conditional null datasets with 256 observations. Use only the evaluation nulls. Reconstruct the simulated endpoints and the four [penguin covariates](../extension/challenge-data/README.md) and verify the complete data hashes against all four original methods. Each case uses its own random draws.

## Controls

Test marginal independence using only X and Y. Each test is two-sided at 5%.

| Endpoints | Statistic and reference |
| --- | --- |
| Continuous and continuous | Absolute Spearman correlation, permuting the ranks of Y |
| Continuous and binary | Absolute deviation of the rank sum for Y = 1 from its permutation mean, permuting the group labels |
| Binary and binary | Fisher's exact test for the 2 × 2 table, summing probabilities no larger than the observed table probability under fixed margins |

For both permutation tests, use midranks and 1,999 independent random permutations, with replacement across permutations. Include ties in the upper tail of the absolute statistic. Add one to both the count and the denominator. Multiplying each centered midrank by two permits integer comparisons. For continuous X and binary Y, the dot product of the centered ranks of X with Y equals the centered rank sum. With fixed margins a constant endpoint gives p = 1.

## Comparison and scope

Report the share of datasets with p ≤ 0.05 and a pointwise 95% Wilson interval for each control. For each of the original four CI tests at its native cutoff, report the discordant counts and the marginal minus conditional rejection rate. Use 2,000 paired bootstrap samples of datasets for pointwise 95% percentile intervals, with the same resamples for all four comparisons in a case. Each permutation stream uses the plan seed, case index and replicate. Bootstrap streams use the plan seed, case index and a distinct stream number.

The covariates can induce marginal dependence even under the conditional null. Marginal rejections therefore do not estimate conditional Type I error. The rank statistics can miss nonmonotone associations. A low rate alone cannot establish independence or adequate adjustment. This comparison leaves historical grades unchanged.

## Reproduction

Use the current checkout and the extracted `raw/challenge-raw` directory from the [v2.0.0 replay](reproduction.md#replay-the-second-release). On a compute host in the recorded environment, run the following from the repository root with a fresh output directory.

```bash
python -m extension.mixed_marginal .runs/v2/replay/raw/challenge-raw .runs/mixed-marginal
```

The [script](../extension/mixed_marginal.py) checks the earlier records before computing the control decisions. It produces `rates.csv`, `paired.csv` and `summary.json`. The last file includes hashes of the observations, control p-values and decisions in case and replicate order.
