# How stable are the CI test ratings?

**Only 7 of 29 overall power grades repeated in at least 80% of the 2,000 paired bootstrap samples and used at least two designs.** The other 22 repeated less often, including four based on one design. Nine of the 38 configurations had no overall power grade. For native Type I error, 10 of 34 observed symbols repeated in fewer than 80% of samples.

[Ratings and frequencies](stability.csv) · [Individual conditions](conditions.csv) · [Omit one design](omit-design.csv) · [Comparison guide](../../docs/ci-tests/README.md) · [Input and output hashes](summary.json)

## Why a grade can change

| Configuration and scope | Observed power grade | Comparisons | Designs | Same grade | Unrated |
| --- | --- | ---: | ---: | ---: | ---: |
| CIml, mixed | Strong | 2 | 1 | 13.25% | 70.90% |
| FFCI, all inputs | Standard | 30 | 10 | 31.10% | 0.00% |
| GFCM, all inputs | Variable | 51 | 14 | 82.00% | 0.00% |
| OLS GCM, continuous | Standard | 15 | 3 | 100.00% | 0.00% |

[CIml](../../docs/ci-tests/ciml.md) reached 65% calibrated power against a graded alternative and 5% against a symmetric one in the same continuous–binary design. Its attained null rate was 12/160, exactly at the 7.5% eligibility ceiling. In resamples, CIml qualified for comparison 61.95% of the time. Only 29.10% of all resamples also had enough eligible method classes to compute relative power. The original Strong label returned in 265 of 2,000 samples.

[FFCI](../../docs/ci-tests/ffci.md) retained enough comparisons in every resample, but its grade was Variable in 68.9%. A stable power label can also coexist with an unstable Type I error symbol. [OLS GCM](../../docs/ci-tests/gcm.md) kept Standard throughout, while its ○ symbol returned only 31.6% of the time. That symbol requires *every* eligible null estimate to stay in the band. The number and difficulty of the settings differ across configurations.

## Interpreting a row

Select a configuration and an input type. `All` pools the same evidence used by the guide. For calibrated power, compare these columns.

| Column | Meaning |
| --- | --- |
| `power_comparisons`, `power_designs` | Matched alternatives and distinct generator groups or fitted networks contributing to the observed grade |
| `power_same_grade` | Fraction of all resamples returning the original grade, including samples that lost eligibility in the denominator. Blank if the original grade was unavailable |
| `power_unrated` | Fraction with fewer than two matched comparisons |
| `power_strong`, `power_standard`, `power_weak`, `power_variable` | Unconditional frequencies of the four labels. Together with `power_unrated` they sum to one |

The native Type I error columns use the same convention. `near`, `intermediate` and `high` correspond to ○, △ and ×. A high repeat frequency for × means repeated evidence of overrejection. The [evaluation plan](../../docs/evaluation-plan-v2.md) flags power grades based on a single design or repeated in fewer than 80% of resamples. Both cutoffs are descriptive.

A design counts each fitted network once across sample sizes. Synthetic studies count each generator class once across studies and parameter settings, combining the balanced and rare continuous–nominal designs. These counts describe diversity. They do not imply that each class is an independent random draw from a larger population. A repeatable grade can still depend on one design. The omission table drops all its conditions together and recalculates the observed grade.

## What was resampled?

- **Standalone studies.** Within each study and case, resample the reference null datasets, evaluation null datasets and each alternative separately. Share each set of indices across all methods and use the same resampled reference for the evaluation nulls and all alternatives.
- **External networks.** Resample datasets within each half of the original even–odd split, retaining all queries, failures and methods on a dataset. Evaluate each half against the other half's pooled nulls and combine the held-out counts.
- **Native Type I error.** Repeat the guide's completion, size and overrejection checks. The lower 95% interval limit uses the Wilson formula in standalone studies. On networks it uses 2,000 inner resamples of whole draws, reusing the original index matrix within each network and sample size.
- **Calibrated power.** Recompute inclusive reference ranks and all eligibility decisions, including the minimum of three eligible method classes. Recompute the median across class medians before rating the differences. Keep complete scheduled denominators. A resample may omit a failed call or repeat it. The conditions table shows how often a method qualified and how often it also had enough competitors for a comparison.

All frequencies condition on the observed populations, candidate rosters and data. They measure sensitivity to resampling the existing experiments. They cannot predict performance on a new population, establish validity or provide confidence intervals for a method's rank. The original experiments used different case mixes and sample sizes across methods.

## Reproduce

Run from the repository root with the [core dependencies](../../requirements-core.txt). The compact archive contains ordered p-values and missing-call markers. The runner checks the original rates, completion counts, native flags and power differences before reporting resampling frequencies. Compare the archive digest and table hashes with [the execution record](summary.json).

```bash
python -m extension.rating_stability suites/rating-stability.json "$work/replay" \
  --replay "$work/queries.json.gz"
```

To regenerate the archive, supply each original standalone accuracy directory and the external network directory containing `raw/` and `prepared/truth/`. These inputs are stored separately from the repository. The extractor checks the published CSV digests and the network run receipt. The corrected categorical replay replaces extension shards 3 and 4. Use fresh output paths.

```bash
python -m extension.rating_stability suites/rating-stability.json "$work/stability" \
  --holdout "$holdout" --extension "$extension" --categorical "$corrected" \
  --gfcm "$gfcm_ffci" --typed "$typed" --networks "$networks" \
  --export "$work/queries.json.gz"
```

[Settings and source hashes](../../suites/rating-stability.json) · [Extraction](../../extension/rating_inputs.py) · [Rating calculation](../../extension/rating_stability.py)
