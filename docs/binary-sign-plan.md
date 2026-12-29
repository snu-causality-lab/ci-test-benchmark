# A paired check of the binary null

This follow-up uses the four categorical configurations from the
[continuous and categorical challenge](../results/challenge-v2/README.md).
It asks whether their null rejection rates change when the shared causes
reinforce each other. We chose this question after seeing the original results
and use [fresh draws](../suites/binary-sign.json). The comparison leaves the
original benchmark panels and ratings unchanged.

For each of 2,000 pairs generate 256 rows of six independent fair binary
covariates. Recode the first two to A and B in {−1, +1}. Generate independent
standard normal errors E and F, independent of the covariates. Set
X = 1{0.6A − 0.3B + E > 0} and Y = 1{0.3A ± 0.5B + F > 0}. The plus sign
gives near cancellation and the minus sign gives reinforcement. Keep all
covariates, errors and method seeds fixed within each pair. X and Y are
conditionally independent given the covariates under either sign.

Both conditional success probabilities remain additive in A and B. With a
zero threshold, reversing A and B together complements the probability, so
the interaction coefficient is zero. The comparison isolates one change in
confounding and cannot establish performance on general categorical networks.

Run both stratified G² tests, Tetrad DG-LRT and the authors' GFCM with the
original settings. Use the same unadjusted Fisher Z calculation as the
[marginal comparison](../results/size-selection/challenge-marginal.csv) as a diagnostic
of marginal correlation. Its Gaussian reference has no nominal CI guarantee
for these binary outcomes.

Report rejection at native p ≤ 0.05 with Wilson 95% intervals, completion
and failure bounds. For each method report reinforcement minus cancellation,
the discordant counts and a pointwise 95% percentile interval from 2,000
paired bootstrap samples. Use the same resampled pairs for every method.
Withhold the paired estimate if a call fails. The study measures only null
rejection. It does not estimate power or address multiple comparisons.

Use the [GFCM and Tetrad environment](reproduction.md#run-the-gfcm-and-ffci-comparison)
with one CPU and one thread per numerical library. Run indices 0 through 19
once. Each method uses a fresh worker per block. Timing includes the first
call's backend initialization. Peak memory refers to the worker across
the block, including both signs. Keep logs separate from the raw files.

```sh
python -m extension.one_cpu -m extension.binary_sign RAW INDEX
python -m extension.binary_sign_summary RAW OUTPUT
python -m extension.binary_sign_summary OUTPUT/trials.csv.gz REPLAY
```
