# Compare your conditional independence test

Run a trusted Python function against one or more baseline configurations on the [standalone evaluation](evaluation-plan-v2.md). Each query uses the same observations across methods. The generated report includes native and calibrated Type I error and power, paired differences, completion, time and peak memory.

## Try the example

Use Python 3.11 on Linux with the [core dependencies](../requirements-core.txt) installed. From the repository root, choose a fresh output directory on a compute host. The example uses only NumPy and SciPy.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m extension.participate run examples.normal_scores:test .runs/demo
```

This command validates the adapter, runs the comparison and writes `.runs/demo/README.md`. The demonstration uses a separate seed, 30 draws per stream and 200 bootstrap resamples. It is intended for checking integration. To verify the saved comparison or print the report, run the following.

```bash
python -m extension.participate compare .runs/demo
python -m extension.participate report .runs/demo
```

## Supply a method

Copy [the example](../examples/normal_scores.py) to an importable Python module. Pass its name and function as `module:function`. Only load code you trust. Importing and running the module executes Python code with your permissions.

- Use the signature `test(x, y, z, *, rng, column_types)`. Return one finite numeric p-value in [0, 1].
- X and Y have shape `(n,)`. Z has shape `(n, d)`. Keep all input arrays unchanged. The tuple `column_types` declares each column in X, Y, Z order as `continuous` or `nominal`. Numeric codes for nominal columns represent distinct categories.
- Use the supplied NumPy generator for randomness. Two calls with identical inputs and seeds must agree within an absolute tolerance of 10⁻¹². Validation uses separate data and checks each selected case. It cannot establish statistical validity.
- Freeze your adapter and settings before evaluation. Keep the function independent of the case, split, replicate and previous queries. Include any fitting or tuning in the call. Use one CPU and avoid additional workers.

Run a full comparison of the example and two registered methods on the linear and curved designs at n = 256 with two conditioning variables.

```bash
python -m extension.participate validate examples.normal_scores:test --cases 0 4
python -m extension.participate run examples.normal_scores:test .runs/full \
  --cases 0 4 --baseline fisher_z gcm_linear --full
```

Case indices start at zero in the [manifest](../suites/challenge-v2.json). Cases 0–11 use continuous data, 12–13 categorical data and 14–16 mixed inputs. The example accepts only continuous inputs. Choose compatible baselines from each case's fixed panel. Without `--baseline`, each case uses its first listed method. Some methods require [additional backends](reproduction.md#install-the-recorded-backends). The full run uses the registered data streams with 240 reference nulls, 240 evaluation nulls and 240 draws per alternative. It is a comparison on selected cases, independent of the published guide ratings.

## Read the output

| File | Contents |
| --- | --- |
| `README.md` | Rejection rates and paired differences in percentage points relative to the first baseline, with 95% intervals |
| `comparison.csv` | Fractions, differences on the 0–1 scale, failure bounds, CPU and wall times, warning counts and peak RSS |
| `trials.csv` | Individual dataset hashes, methods, p-values, errors and measurements |
| `run.json` | Cases, seed, adapter file hash, benchmark hashes, software versions and result checksums |

Check the two null rates for each method before interpreting power. Calibrated p-values use the rank `(1 + count(reference ≤ observed)) / (1 + reference size)`. These comparisons require labeled reference nulls. Full comparisons use 2,000 pointwise paired bootstrap resamples. For calibration, the bootstrap resamples the reference and evaluation datasets separately with shared indices across methods. It refits the cutoff in every resample.

Rates use valid answers. The CSV gives lower and upper bounds over scheduled calls if all missing answers count as nonrejections or rejections. Missing reference answers disable calibrated estimates for that method. Paired differences require complete answers for both methods on the relevant streams. Input mutation, missing installations and worker crashes stop a run. Other per-call exceptions appear as failures. Set a job time limit on your compute host.

Each method runs in a fresh worker per case. Linux workers bind to one logical CPU. Elapsed and CPU time cover the individual call and exclude data generation and worker startup. Memory is the process high-water mark, including prior calls. The comparison command checks hashes and reconstructs the tables from saved trials without rerunning the test. Keep the same source revision and Python environment. Archive the adapter's dependencies and exact settings separately because its file hash covers only the entry module.
