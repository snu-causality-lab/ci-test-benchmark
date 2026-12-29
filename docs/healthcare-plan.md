# Does changing the fixed queries improve selection on HEALTHCARE?

We chose HEALTHCARE after [local selection](../results/networks/local/README.md) scored below the mixed-data default at all five sample sizes in both splits. This retrospective comparison changes the queries used to choose a CI test. It keeps the target network, training draws, candidate tests and evaluation searches fixed.

## Queries and labels

Run PC-Stable through order two with a d-separation oracle on the seven original search variables. Check each answer using two implementations and reproduce the archived skeleton and 198 requests. Use each distinct query once. The [previous trace counts](../results/networks/matched-bank/banks.json) imply 12 d-separated queries and 186 d-connected queries, including 21 marginal comparisons. The [original bank](../results/networks/matched-bank/banks.json) contains eight nulls and eight alternatives at orders one and two.

The primary bank uses the graph labels for every request. Check d-connected queries for a conditional dependence witness in the fitted mixture using the original threshold of 10⁻⁷. If any fall below the threshold, also repeat selection using only witnessed alternatives and all d-separated queries. A missing witness does not establish independence.

## Selection and evaluation

Use the [original manifest](../suites/networks.json) for candidates, seeds, draws, time limits and α = 0.05. Evaluate the full bank on all 48 draws at each of 100, 250, 500, 1,000 and 2,000 observations. A query with a sample-constant endpoint returns p = 1. Omit constant conditioning columns. Give each truth class half the weight and each scheduled query within a class equal weight. Failed calls receive zero credit.

Choose the highest mean balanced accuracy on 24 even-numbered draws. Split weight equally among candidates within 10⁻¹² of the best score. Evaluate the choice on the same 24 odd-numbered PC-Stable searches as the [earlier analysis](network-local-plan.md), then reverse the halves. Failed searches score zero. Compare adjacency F1 with selection on the original 16 queries and with always using GFCM, averaging equally across sample sizes. Report paired 95% percentile intervals from 2,000 resamples within each half and sample size, with choices fixed and with selection repeated.

This comparison changes the number, composition and cost of the queries together. The oracle's queries reflect the known graph. A fitted search can follow another path. The comparison cannot establish how balanced accuracy would work for every query bank or on an unseen network.
