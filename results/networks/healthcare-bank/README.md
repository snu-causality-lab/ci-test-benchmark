# Does the choice of CI queries matter on HEALTHCARE?

**Replacing 16 fixed queries with all 198 queries from an oracle PC-Stable search improved the selected test's mean adjacency F1 by 7.71 and 9.22 points in the two splits.** The selection criterion remained balanced accuracy. The improvement held at all five sample sizes in each split. Always using GFCM, the mixed-data default, still scored higher on average.

[Selected tests](choices.csv) · [Selection frequencies](training.csv) · [All paired differences](contrasts.csv) · [Query list](bank.csv) · [Run record](summary.json) · [Replay](../../../docs/diagnostics-replay.md)

## Same training data and evaluation searches

The comparison uses the seven-variable HEALTHCARE model. At each sample size we chose among the same five CI tests using 24 labeled draws and scored the choice on 24 separate PC-Stable searches. We then swapped the halves. [The original analysis](../local/README.md) identified this network as a large contributor to losses relative to GFCM. We chose this follow-up after seeing that result.

| Mean adjacency F1 difference in points | Even draws train | Odd draws train |
| --- | ---: | ---: |
| Oracle queries − original queries | +7.71 [3.82, 11.30] | +9.22 [4.10, 12.09] |
| Original queries − GFCM | −9.10 [−12.63, −7.03] | −11.90 [−13.80, −8.95] |
| Oracle queries − GFCM | −1.38 [−5.74, 0.60] | −2.68 [−7.13, −0.09] |
| Oracle queries with a dependence check − GFCM | −1.38 [−3.17, 1.05] | −2.48 [−4.46, 0.21] |

F1 uses a 0–100 scale. The five sample sizes have equal weight. Pointwise 95% percentile intervals repeat selection in 2,000 paired bootstrap samples of the training and evaluation draws. They condition on the network and the chosen queries. The two splits reuse the same simulations. [Analysis plan](../../../docs/healthcare-plan.md)

## Which choices changed?

| Observations | Original 16, even train | Original 16, odd train | Oracle 198, either split |
| ---: | --- | --- | --- |
| 100 | DG LRT | FFCI | MXM |
| 250 | DG LRT | Basis-function LRT | MXM |
| 500 | DG LRT | DG LRT | MXM |
| 1,000 | DG LRT | DG LRT | GFCM |
| 2,000 | DG LRT | DG LRT | GFCM |

For example, at n = 1,000 with even draws for training, DG LRT scored 84.4% balanced accuracy on the original queries and GFCM scored 79.4%. On the oracle queries the scores were 77.8% and 83.0%, respectively. Their mean held-out adjacency F1 scores were 56.7 and 76.1. Changing the queries therefore changed which search result the rule selected. The evaluation searches themselves stayed fixed.

[Replacing just the d-connected queries](classes/README.md) improved mean adjacency F1 by 7.71 and 5.93 points. Replacing only the d-separated queries gave −2.15 and −0.14 points. Each comparison uses the original 16 queries as its starting point.

## What the oracle knows

The original 16 queries split evenly between null and alternative, with conditioning sets of size one or two. The oracle used d-separation in the generating graph to run PC-Stable through order two. Its 198 distinct queries included 12 d-separated and 186 d-connected pairs given their conditioning sets, with 21 marginal queries. Both selection rules give each class half the weight and failed calls zero credit. A search using sample CI tests can visit different queries.

For 33 of the 186 d-connected queries, the fitted-distribution check did not find dependence at the specified threshold. This does not prove independence. Repeating selection with the other 153 and all 12 nulls changed one choice, from MXM to GFCM at n = 250 with odd training draws. Both improvements over the original queries remained positive.

[Holding the number of queries at 16](subsets/README.md) still gave mean improvements of 6.14 and 8.12 points when we matched the original counts by truth class and conditioning order. The choice of queries matters even at a fixed count.

The oracle analysis changes query count, composition and cost together. It requires the generating graph and labeled simulations. It cannot by itself determine how to choose a test for an unknown network. [Computation and completion](resources.csv)

## Completion and the repeated GFCM block

Of 100 original worker blocks, 99 finished within the 18-minute Slurm limit. One GFCM block at n = 1,000 completed 11 of 12 draws before the limit. The first attempt recorded 237,402 of 237,600 scheduled answers. A complete repeat of that block on another node used identical draws, seeds, code and CPU limits. All 2,178 p-values available in both attempts matched exactly. The earlier 11 completed draws took 60.57–109.50 seconds each on the first node and 3.66–5.59 seconds each on the second. We cannot attribute the slowdown to a particular cause.

The archive uses the entire repeated block for both answers and costs. It has 237,600 valid answers and 10,800 overlaps with the original 16-query study. No overlapping decision changed at 5%. Reported costs exclude the interrupted attempt. Avoid comparing GFCM speed across these nodes using these records alone.

**What if the missing draw earns zero credit?** Giving GFCM zero training accuracy for draw 11 at n = 1,000 leaves the primary improvement at +7.71 points [3.82, 11.30]. With odd draws for training it changes the choice from GFCM to MXM at that sample size and reduces the mean improvement from +9.22 to +6.36 points [3.53, 11.28]. The intervals repeat selection. Both comparisons still favor the oracle queries over the original 16.

<details>
<summary>Reproduce the first-attempt sensitivity analysis</summary>

To check the effect of the retry, the following calculation assigns zero accuracy to every unrecorded draw in that block. It keeps the other trials and the earlier evaluation searches fixed. Use the inputs from the [replay](../../../docs/diagnostics-replay.md).

```bash
python - "$work" <<'PY'
import csv
import json
from pathlib import Path
import sys
from extension import healthcare_summary as study

assets = Path(sys.argv[1])
spec = json.loads(study.MANIFEST.read_bytes())
plan = json.loads(study.local.PLAN.read_bytes())
scores = study.local.unpack(plan, (assets / "network-scores-v2.5.0.csv.gz").read_bytes())
with (study.PUBLISHED / "bank.csv").open() as f:
    queries = list(csv.DictReader(f))
answers = (assets / "healthcare-answers-v2.6.0.csv.gz").read_bytes()
groups, _ = study.read_answers(spec, plan, scores, queries, answers)
for rep in range(11, 12):
    row = groups[1000, "gfcm_author"][rep]
    row["oracle_fixed"] = row["witnessed_fixed"] = 0.0
for row in study.analyze(spec, plan, groups)["contrasts"]:
    if row["n"] == "all" and row["contrast"] == "oracle_fixed_minus_local_fixed":
        print(row)
PY
```

</details>
