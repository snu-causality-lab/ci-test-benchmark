# Palmer penguins covariates

[penguins.csv](penguins.csv) is the unchanged CSV from the `palmerpenguins` R package, version 0.1.1. The [pinned source](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins.csv) and SHA-256 are recorded in the [challenge manifest](../../suites/challenge-v2.json). The data are available under [CC0](https://allisonhorst.github.io/palmerpenguins/#license).

Horst, A. M., Hill, A. P., and Gorman, K. B. (2020). *palmerpenguins: Palmer Archipelago (Antarctica) penguin data*. [Package citation](https://doi.org/10.5281/zenodo.3960218)

Kristen Gorman and Palmer Station Long Term Ecological Research collected and provided the underlying observations. Gorman, Williams, and Fraser (2014) describe the original study. [Original article](https://doi.org/10.1371/journal.pone.0090081) · [Source datasets and accession details](https://allisonhorst.github.io/palmerpenguins/#references)

## Benchmark use

The generator uses the 333 rows with observed bill length, body mass, species, and sex. It centers and scales the two measurements using the complete pool, samples rows with replacement, and retains species and sex as nominal covariates. It simulates the endpoints under specified conditional laws, with continuous–continuous, continuous–binary, and binary–binary specifications. [Evaluation design](../../docs/evaluation-plan-v2.md#new-standalone-comparisons) · [Generator](../challenge.py) · [Results](../../results/challenge-v2/README.md)
