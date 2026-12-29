# Does the source of the fixed queries affect test selection?

This retrospective analysis uses the [nine fitted networks](protocol.md#external-fitted-networks) and the [original schedule](../suites/networks.json). We chose the comparison after seeing that HEALTHCARE contributed heavily to the difference between selection on two other networks and the type-specific default. We reuse the archived CI answers and PC-Stable searches.

## Selection and evaluation

Keep the candidate sets and five sample sizes unchanged. For each target network and sample size, select a test on even-numbered draws and evaluate its adjacency F1 on odd-numbered draws. Repeat with the halves reversed. Each half contains 24 draws. The two splits reuse the same data.

| Rule | Labeled training simulations | Selection criterion |
| --- | --- | --- |
| `local_fixed` | Target network | Mean balanced accuracy on its fixed queries |
| `fixed` | Two other networks of the same data type | Mean balanced accuracy on their fixed queries |
| `pilot` | The same two other networks | Mean PC-Stable adjacency F1 |
| `typed_default` | None | Fisher Z for continuous data, stratified G² for categorical data, GFCM for mixed data |

Within a draw, give equal weight to the fractions of scheduled null and alternative queries answered correctly at α = 0.05. Failed queries earn zero in the corresponding class. Failed searches earn zero adjacency F1. Average the two source networks equally. Split the weight equally among candidates within 10⁻¹² of the maximum. Average their outcomes on the evaluation draws.

The main contrasts compare `local_fixed` with `fixed` and `typed_default`. The local rule needs labeled simulations from the target distribution and uses half as many training datasets as the transferred rule. These comparisons describe the value of those particular training sources under the archived design. They cannot isolate a pure effect of network similarity.

## Sensitivity to target composition

Average paired F1 differences over the 45 network and sample size combinations, over each network's five sizes, and over the 40 combinations remaining after omitting one evaluation target at a time. Omission leaves all training choices intact. The omitted network can still train rules for the other targets. Count higher, tied and lower cell means using a tolerance of 10⁻¹².

Use the original 2,000 paired bootstrap resamples within each network, sample size and split half. Reuse each sampled draw across tests and whenever that network serves as a training source for multiple targets. Report pointwise 95% percentile intervals both holding choices fixed and repeating selection in each resample. Both condition on the fitted networks. Check the original choices, scores and aggregate contrasts against the [archived tables](../results/networks/README.md).
