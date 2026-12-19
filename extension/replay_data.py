"""Pinned published generators and paired variations of the sawtooth null."""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path

import numpy as np

from ci_benchmark.runner import seed_for


SOURCE_SHA256 = {
    "gfcm": "d2b3a25563a1679a8714dbfde3dbecb7c49996493acdb206f9dc0422635d84be",
    "popescu": "431c2c2e17a52246ceca83f0bc43e716921599a5b11e37491acf126dee2570da",
}
SAWTOOTH_SD = 0.20


@dataclass(frozen=True)
class Query:
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    types: tuple[str, ...]
    x_mean: np.ndarray | None = None


@lru_cache(maxsize=2)
def author_source(name):
    path = Path(os.environ["CI_BENCHMARK_REPLAY_SOURCE"]) / f"{name}_dgp.py"
    if sha256(path.read_bytes()).hexdigest() != SOURCE_SHA256[name]:
        raise ValueError(f"{name} generator differs from the verified source")
    spec = spec_from_file_location(f"ci_replay_{name}", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _gfcm(case, split, seed):
    if version("dagsampler") != "0.4.0":
        raise ValueError("GFCM replay requires dagsampler==0.4.0")
    from dagsampler import CausalDataGenerator

    pairing = case["pairing"]
    suffix = "alt" if split == "alternative" else "null"
    config = author_source("gfcm").tab_mixed_conditional(case["n"], seed)[f"{pairing}_{suffix}"]
    simulation = CausalDataGenerator(config).simulate()
    labels = [
        row["is_independent"] for row in simulation["ci_oracle"]
        if {row["x"], row["y"]} == {"X", "Y"} and set(row["conditioning_set"]) == {"Zc", "Zk"}
    ]
    if labels != [split != "alternative"]:
        raise ValueError(f"author oracle disagrees with the declared label for {pairing}/{split}")
    data = simulation["data"]
    x, y = (data[column].to_numpy(float) for column in ("X", "Y"))
    z = data[["Zc", "Zk"]].to_numpy(float)
    types = tuple("continuous" if endpoint == "C" else "nominal" for endpoint in pairing)
    return Query(x, y, z, (*types, "continuous", "nominal"))


def _popescu(case, split, seed):
    module = author_source("popescu")
    info = dict(beta_lower_limit=-1.0, beta_upper_limit=1.0, noise_mean=0.0, noise_std=1.0)
    coupling = 0.5 if split == "alternative" else 0.0
    state = np.random.get_state()
    np.random.seed(seed)
    try:
        z, z_types = module.generate_z(case["n"], 1, 1, info, num_classes=case["binomial_trials"])
        array, xyz, types = module.generate_x_and_y(z, z_types, data=info, coupling=coupling)
    finally:
        np.random.set_state(state)
    if not np.array_equal(xyz, (0, 1, 2, 2)) or not np.all(types == (0, 0, 0, 1)):
        raise ValueError("unexpected types or variable order in the Confounder dataset")
    return Query(array[:, 0], array[:, 1], array[:, 2:], ("continuous", "continuous", "continuous", "nominal"))


def _sawtooth(case, split, seed):
    rng = np.random.default_rng(seed)
    n = case["n"]
    zc, zk = rng.standard_normal(n), rng.integers(8, size=n)
    ex, ey = rng.standard_normal((2, n))
    shift = case["category_shift"] * (zk % 2)
    mean_x = zc + shift
    mean_y = mean_x + case["quadratic"] * zc**2
    rho = case["rho"] if split == "alternative" else 0.0
    x = mean_x + SAWTOOTH_SD * ex
    y = mean_y + SAWTOOTH_SD * (rho * ex + np.sqrt(1 - rho**2) * ey)
    return Query(x, y, np.column_stack((zc, zk)), ("continuous", "continuous", "continuous", "nominal"), mean_x)


def draw(suite, case, split, replicate):
    """The published designs use their released evaluation seed ranges."""
    if case["source"] == "sawtooth":
        seed = seed_for("sawtooth-paired", suite["seed"], split, replicate)
        return _sawtooth(case, split, seed)
    seed = case["reference_seed"] if split == "reference" else case["evaluation_seed"]
    return {"gfcm": _gfcm, "popescu": _popescu}[case["source"]](case, split, seed + replicate)
