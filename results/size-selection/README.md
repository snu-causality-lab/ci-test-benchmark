# How much does the Type I error screen change power comparisons?

[Follow-up study · Hold the number of comparisons fixed](../grade-counts/README.md)

**Removing the screen changes 13 of 29 overall power grades.** All four Weak grades change. For a specific application, start with [native Type I error on shared data](../../docs/ci-tests/README.md#native-type-i-error-on-shared-data), then compare power and attained size on relevant alternatives. The grades depend on which alternatives and competitors enter the comparison.

This retrospective analysis uses the original p-values. It leaves the registered comparisons, the [historical grades](../rating-stability/stability.csv) and the [separate 17-setting evaluation](../challenge-v2/README.md) intact. No configuration was retuned.

[Grades by test and input type](grades.csv) · [Reasons for exclusion](conditions.csv) · [Panel means and size ranges](panel-power.csv) · [Paired differences](challenge-paired.csv) · [Reproduce](#reproduce)

## What changes for a test?

All comparisons use inclusive reference ranks at 5% and require complete reference, null and alternative calls. The original screen also requires the observed null rejection rate after calibration to lie between 2.5% and 7.5%, inclusive. Removing it admits complete results at any attained size.

| Original overall grade | Original count | With all complete calls |
| --- | ---: | --- |
| Variable | 8 | 8 Variable |
| Standard | 17 | 8 Standard, 9 Variable |
| Weak | 4 | 3 Standard, 1 Variable |
| Unrated | 9 | 8 unrated, 1 Standard |

[SplitKCI](../../docs/ci-tests/splitkci.md#splitkci-fixed), [FastKCI](../../docs/ci-tests/fastkci.md) and [KCI with a mixed kernel](../../docs/ci-tests/kci.md#kci-rbf-delta) moved from Weak to Standard. [Conditional distance covariance](../../docs/ci-tests/conditional-distance-covariance.md#cdcsis-author) moved from Weak to Variable. [CMIknnMixed](../../docs/ci-tests/cmiknnmixed.md) gained a grade as its comparison count rose from one to four. The same **overall labels** result when we remove the screen only for standalone simulations and keep the original network rule.

A grade can change even when the test's own results stay fixed. [CIml](../../docs/ci-tests/ciml.md) kept both mixed-data comparisons and went from Strong to Standard as the eligible competitors changed. Each comparison uses the median of the eligible method families' medians. Each comparison requires at least three families. A grade requires at least two comparisons. See the [full definitions](../../docs/ci-tests/README.md#how-to-read-the-ratings).

**What if we exclude ties at the cutoff?** With complete calls and this restriction alone, 15 of the 29 grades stay the same, five change and nine lose enough comparisons to become unrated. We omit a method on an alternative if the reference cutoff is repeated or a null or alternative p-value equals it. On networks this check applies within each fold. It can disproportionately remove tests with discrete p-values. The complete-call analysis keeps ties and uses the original conservative rank rule throughout.

## How often can the screen exclude a valid test?

Even an exactly uniform native p-value can miss the band. A finite reference sample supplies a random cutoff. Another sample estimates the rejection probability at that cutoff. Both contribute variation.

| Reference / evaluation nulls | Required rejections | Exclusion under an ideal continuous null | Observed exclusions among complete streams | Among streams with no repeated null p-values |
| --- | ---: | ---: | ---: | ---: |
| 100 / 160 | 4–12 | 29.32% | 41/111 | 29/78 |
| 240 / 240 | 6–18 | 16.12% | 18/80 | 18/78 |
| 320 / 400 | 10–30 | 9.98% | 12/62 | 2/32 |
| 1,000 / 1,000 | 25–75 | 0.94% | Planning example | — |

Each stream is one method on one null setting, counted once across its alternatives. Four more streams at 100 / 160 lacked complete results. The final column checks for *any* exact duplicate in the combined reference and evaluation nulls. This is stricter for the nulls than checking ties at the cutoff. Absence of observed ties cannot establish continuity. Methods share data and some dimensions share endpoints, so the observed counts are dependent. [Null streams](nulls.csv) · [Exact probabilities and counts](exclusion.csv)

For example, kernel ridge GCM on the Gaussian copula at 144 observations passed with 18/400 rejections on the holdout. It missed with 1/160 and 3/160 in two other studies. Seeds and reference budgets differ. A single exclusion tells us little about whether calibration consistently fails.

<details>
<summary>Exact calculation for a common continuous null distribution</summary>

Let the reference and evaluation samples be independent, with independent p-values from the same continuous distribution. For m reference draws, the inclusive rank rule rejects below reference order statistic k = floor((m + 1) / 20). Its null probability has distribution Beta(k, m + 1 − k) by the probability integral transform. The number of rejections in n evaluation draws is beta-binomial with those parameters. Sum its mass outside the inclusive integer bounds in the table. The implementation counts pooled label orders, and a separate check uses the beta-binomial probability recurrence.

Uniformity of the native p-values is unnecessary. This calculation describes sampling variability after rank calibration. It does not assess native Type I error. Shared queries, discrete values and missing calls can violate its assumptions. We omit external network banks from this calculation.

</details>

## Which comparisons survive?

A fixed panel keeps a condition only if **every** candidate qualifies. The exclusions above are per method. Multiplying their probabilities would assume independence across tests on the same data.

| Jointly scheduled conditions | Original screen | All complete | Complete with no cutoff ties |
| --- | ---: | ---: | ---: |
| [Earlier standalone alternatives](../common-panel-power/README.md) | 8/19 | 19/19 | 14/19 |
| [External network and sample size pairs](../networks/rank-calibration/README.md) | 36/45 | 39/45 | 38/45 |
| [Separate challenge settings](../challenge-v2/README.md), per alternative | 6/17 | 17/17 | 15/17 |

The [panel means](panel-power.csv) weight each generator group or fitted network equally after averaging its retained conditions. The challenge gives each setting equal weight within a data type and reports the three alternatives separately. Minimum and maximum attained sizes refer to individual conditions. Different rules can change both the number and composition of the retained settings.

**Two omitted quadratic alternatives.** In the typed mixed panel at n = 160 and 256, GFCM had 62.50% and 93.75% calibrated power at attained sizes of 6.88% and 5.63%. Each alternative failed the joint screen because three other candidates missed the band. The five configurations completed every call and had no cutoff ties on these alternatives. [All five methods and their attained sizes](../common-panel-power/method_cells.csv)

## A paired example on the same five tests

Under the stronger local alternative, the difference in mean calibrated power between kernel ridge GCM and Fisher Z changed sign when all 12 continuous settings entered the comparison.

| Conditions | GCM power (mean size) | Fisher Z power (mean size) | GCM minus Fisher Z | Central 95% of paired resamples |
| --- | ---: | ---: | ---: | ---: |
| Four retained by the screen | 71.46% (4.90%) | 74.48% (4.79%) | −3.02 points | −10.83 to +12.92 |
| All twelve | 66.04% (4.93%) | 61.39% (4.34%) | +4.65 points | +0.62 to +7.01 |

These are different sets of conditions. The means can conceal unequal attained sizes, and the calibration uses the true null generator. Neither row identifies the better test for a new dataset. [Per-setting results](../challenge-v2/rates.csv) · [All panels and effects](challenge-paired.csv)

We refit cutoffs and reapply the screen in 2,000 paired bootstrap resamples, preserving shared draws across methods and nested dimensions. Reference, evaluation null and alternative samples are resampled separately. **No common setting survived** in 148 resamples for continuous inputs, 1,013 for categorical inputs and 995 for mixed covariates. The displayed percentiles condition on at least one surviving setting. They describe resampling variation for these designs and provide no simultaneous or post-selection coverage guarantee.

## Reproduce

For a byte-for-byte match including historical source hashes, use [the analysis commit](https://github.com/snu-causality-lab/ci-test-benchmark/tree/17b194512645fd4cc84056c05f90c2fc29df314b) with the [recorded Python environment](../../docs/reproduction.md#install-the-recorded-backends) and the [v2.0.0 trial archive](https://github.com/snu-causality-lab/ci-test-benchmark/releases/tag/v2.0.0). From the repository root, set `archive` to the downloaded file and `work` to a fresh path on a compute host. The first step checks the published SHA-256 before extracting.

```bash
set -eu
python - "$archive" "$work" <<'PY'
from pathlib import Path
import sys, tarfile
from extension.replay_release import digest, PIN

archive, work = map(Path, sys.argv[1:])
if digest(archive) != PIN:
    raise ValueError("Different v2.0.0 archive")
work.mkdir(parents=True, exist_ok=False)
with tarfile.open(archive) as data:
    data.extractall(work / "raw", filter="data")
PY
raw="$work/raw"
out="$work/tables"
python -m extension.challenge_diagnostics "$raw/challenge-raw" "$work/diagnostics"
python -m extension.size_selection "$raw/queries.json.gz" "$work/diagnostics/challenge-cells.csv" "$out"
cp "$work"/diagnostics/* "$out/"
python -m extension.check_size_selection "$raw/queries.json.gz" "$out" > "$out/independent.json"
for file in "$out"/*; do cmp "$file" "results/size-selection/$(basename "$file")"; done
```

The [analysis](../../extension/size_selection.py) checks 1,736 original rate and count records, all screened grades and the fixed panels. The [independent implementation](../../extension/check_size_selection.py) counts inclusive ranks directly and uses rational arithmetic for the grade comparisons. It reads the verified [challenge aggregates](challenge-cells.csv) for panel checks. The [challenge replay](../../extension/challenge_diagnostics.py) also checks the original data hashes for the [unadjusted Fisher Z comparison](../challenge-v2/README.md#what-happens-if-we-ignore-z).

[Analysis specification](../../suites/size-selection.json) · [Input and output hashes](summary.json) · [Challenge checks](challenge-diagnostics.json) · [Independent checks](independent.json)
