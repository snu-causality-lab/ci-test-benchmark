"""Pinned author and Tetrad tests for explicitly typed CI queries."""

from functools import lru_cache
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import sys
from threading import Lock

import numpy as np

from .column_types import encoded_columns
from .ffci_adapter import TETRAD_REVISION, _dataset, _query_pvalue
from .r_extensions import _pvalue, _r_package


MXM_BACKEND = "MXM 1.5.5 ci.mm and ordinal.reg sourced from the CRAN archive; Rfast 2.1.5.2, nnet 7.3-21"
MXM_SETTINGS = "Native symmetric directional p merge; linear, binomial, multinomial or ordinal fits."
DG_BACKEND = f"Tetrad IndTestDegenerateGaussianLrt, JAR from py-tetrad {TETRAD_REVISION}"
DG_SETTINGS = "Tetrad default Gaussian likelihood-ratio reference with categorical indicator columns."
BF_BACKEND = f"Tetrad IndTestBasisFunctionLrtFullSample, JAR from py-tetrad {TETRAD_REVISION}"
BF_SETTINGS = "Explicit basis truncation 2 and ridge 1e-6; nominal indicators for ordered and unordered factors."

MRCIT_REVISION = "0cc3a72af3db5a5280fc7ca60bea97acd338c387"
MRCIT_BACKEND = f"HCM author Python source {MRCIT_REVISION}, R momentchi2 0.1.5"
MRCIT_SETTINGS = "Fresh test per query, 100 Z and 10 XY Fourier features, no downsampling, LPB4/HBE, native one-hot and biweight preprocessing."

_MRCIT_LOCK = Lock()
_SOURCE_HASHES = {
    "RCIT.py": "3222d155918daad285a01032c91e45d50dd1ad91971a0b7a0066c18bf7a164d7",
    "utils.py": "4b32fb9e453b3d33c837c7b1fc586a0a411518dc62d2003162fa9173e860604e",
    "MXM_1.5.5.tar.gz": "943d7d3ff8496bad43329614922795b0777fa0787fdfd98f71d90a1a9c952497",
}


def _source_path(name):
    directory = os.environ.get("CI_BENCHMARK_MIXED_SOURCE")
    if not directory:
        raise ImportError("Set CI_BENCHMARK_MIXED_SOURCE to the pinned mixed test source directory")
    path = Path(directory).resolve() / name
    if not path.is_file() or sha256(path.read_bytes()).hexdigest() != _SOURCE_HASHES[name]:
        raise ImportError(f"source hash mismatch for {name}")
    return path


@lru_cache(maxsize=1)
def _mxm():
    import tarfile

    archive = _source_path("MXM_1.5.5.tar.gz")
    ro = _r_package("Rfast", "2.1.5.2")
    _r_package("nnet", "7.3.21")
    with tarfile.open(archive, "r:gz") as source:
        ordinal = source.extractfile("MXM/R/ordinal.reg.R").read().decode()
        mm = source.extractfile("MXM/R/ci.mm.R").read().decode()
    # Resolve the package-qualified sibling to the same pinned function in this environment.
    environment = ro.r["new.env"]()
    ro.r["eval"](ro.r["parse"](text=ro.StrVector(ordinal.splitlines())), envir=environment)
    mm_lines = mm.replace("MXM::ordinal.reg", "ordinal.reg").splitlines()
    ro.r["eval"](ro.r["parse"](text=ro.StrVector(mm_lines)), envir=environment)
    return ro, environment["ci.mm"]


def run_mxm(x, y, z, _rng, _truth, *, column_types):
    ro, ci_mm = _mxm()
    data = {}
    for i, ((values, levels), kind) in enumerate(zip(encoded_columns(x, y, z, column_types), column_types, strict=True)):
        data[f"V{i}"] = (
            ro.FloatVector(values) if levels is None
            else ro.r["factor"](ro.IntVector(values), ordered=kind == "ordinal")
        )
    conditions = ro.IntVector(range(3, z.shape[1] + 3)) if z.shape[1] else ro.NULL
    statistic, log_pvalue, _ = ci_mm(1, 2, conditions, ro.DataFrame(data))
    return _pvalue(statistic, np.exp(log_pvalue), "MXM ci.mm")


def run_dg(x, y, z, _rng, _truth, *, column_types):
    tetrad, dataset, variables, conditions = _dataset(x, y, z, column_types=column_types)
    return _query_pvalue(tetrad.search.test.IndTestDegenerateGaussianLrt(dataset), variables, conditions)


def run_bf(x, y, z, _rng, _truth, *, column_types):
    tetrad, dataset, variables, conditions = _dataset(x, y, z, column_types=column_types)
    test = tetrad.search.test.IndTestBasisFunctionLrtFullSample(dataset, 2, 1e-6)
    return _query_pvalue(test, variables, conditions)


def _load_module(name, path):
    module_spec = spec_from_file_location(name, path)
    module = module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def _mrcit():
    _r_package("momentchi2", "0.1.5")
    utils = _load_module("ci_benchmark._hcm_utils", _source_path("utils.py"))
    existing_utils = sys.modules.get("utils")
    sys.modules["utils"] = utils
    try:
        author = _load_module("ci_benchmark._hcm_rcit", _source_path("RCIT.py"))
    finally:
        if existing_utils is None:
            del sys.modules["utils"]
        else:
            sys.modules["utils"] = existing_utils
    return utils, author.RCITIndepTest


def run_mrcit(x, y, z, rng, _truth, *, column_types):
    import pandas as pd

    with _MRCIT_LOCK:
        utils, test = _mrcit()
        data = pd.DataFrame({
            i: utils.normalize_biweight(values).astype(np.float32) if levels is None else values.astype(object)
            for i, (values, levels) in enumerate(encoded_columns(x, y, z, column_types))
        })
        columns = utils.data_preprocess(data)
        state = np.random.get_state()
        np.random.seed(int(rng.integers(2**32)))
        try:
            return float(test(columns, down=False, num_f=100, num_f2=10).fit(0, 1, list(range(2, len(columns)))))
        finally:
            np.random.set_state(state)
