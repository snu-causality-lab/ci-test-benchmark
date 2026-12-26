# How the calibration rule affects power comparisons

**The guide's power labels were stable, but mixed-data coverage fell from 13 to 11 of 15 conditions.** The guide now uses inclusive ranks for both standalone tests and external networks. For a specific application, check whether your network and sample size contributed to the rating. [All conditions and exclusions](conditions.csv) · [Guide ratings and counts by rule](../../../docs/ci-tests/power-by-rule.csv)

| Data | Candidates | Retained with fractional rejection | Retained with inclusive ranks | Change in mean power on shared conditions |
| --- | ---: | ---: | ---: | ---: |
| Continuous | 4 | 15/15 | 15/15 | −0.43 to −0.21 pp |
| Categorical | 5 | 10/15 | 10/15 | −0.72 to −0.24 pp |
| Mixed | 5 | 13/15 | 11/15 | −1.54 to −0.52 pp |

Each condition pairs a fitted network with a sample size. Every candidate must complete the fixed null and alternative queries and attain a calibrated Type I error of 2.5% to 7.5%. The last column compares exactly the same conditions under both rules, averaging within each network and then across networks. Ranges span configurations and are in percentage points. The largest change was for the basis-function likelihood ratio test (BF-LRT), from 49.31% to 47.77%. [Power on the intersection](shared_power.csv) · [Power on each rule's own retained conditions](power.csv)

All 14 external configuration-by-panel labels on common conditions stayed the same. The [guide](../../../docs/ci-tests/README.md) also includes standalone results and allows the eligible conditions to vary by configuration. Its nine configurations with network evidence kept their overall and input-specific labels. GFCM lost two mixed comparisons and BF-LRT lost one.

## Why two mixed conditions dropped out

The table shows held-out rates for the configurations responsible for the additional exclusions. Power in these rows is descriptive. Each row fails the guide's Type I error criterion under inclusive ranks.

| Network and sample size | Test | Native Type I error | Fractional Type I error | Rank Type I error | Fractional power | Rank power |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| HEALTHCARE, 2,000 | GFCM | 16.93% | 5.00% | 0.00% | 45.64% | 40.36% |
| HEALTHCARE, 2,000 | BF-LRT | 32.29% | 5.04% | 0.00% | 39.98% | 0.00% |
| SANGIOVESE, 500 | GFCM | 13.54% | 4.69% | 2.08% | 58.33% | 56.25% |

On HEALTHCARE, 18 of 192 reference nulls in each half tied at GFCM's smallest observed null p-value. The original rule credited each boundary tie with 0.5333 of a rejection. The inclusive rank at that value was 19/193, above 5%. Some alternative p-values were smaller, so power remained positive. For BF-LRT, 14 and 16 reference nulls tied at zero in the two halves. Even a zero p-value could not pass the rank cutoff.

On SANGIOVESE, each reference half had 96 null queries and a single value at the original cutoff. The finite rank grid also matters. The original rule admitted values below the fifth order statistic and gave partial credit at that statistic. The rank rule required a value strictly below the fourth. Across the two evaluation halves, null rejections fell from 9 to 4 out of 192.

## How to read the tables

For each method and condition, we used opposite halves of the 48 draws for reference and evaluation, swapped their roles and pooled the held-out counts. The [original rule](../../common-panel-power/README.md) gives fractional credit at the boundary to attain 5% in the valid reference nulls. The guide rejects when `(1 + count(reference p ≤ evaluated p)) / (B + 1) ≤ 0.05` for B reference nulls. Five of 420 reference halves had missing answers and could not supply ranks. The corresponding pooled estimates are unavailable.

The query bank pools different nulls and reuses observations within each draw. These rates describe the selected networks and queries. They do not establish error control for a new query or an adaptive graph search. This retrospective analysis reused the original p-values and reproduced all 630 rows of the original calibration table.

[Calibration by method and split](calibration.csv) · [Method eligibility](method_cells.csv) · [Coverage](coverage.csv) · [Input and output hashes](summary.json) · [Independent calculation](independent-check.json) · [Reproduce from public tables](../../../docs/reproduction.md#replay-network-calibration-and-mehra-search-scores)
