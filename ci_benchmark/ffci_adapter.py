"""Run Ramsey's Tetrad FFCI at its native defaults."""

from functools import lru_cache
from hashlib import file_digest
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path

import numpy as np

from .column_types import encoded_columns


TETRAD_REVISION = "acd876e87223452709516bc9037a04087e92244b"
TETRAD_SHA256 = "e2073ae80f6bb2fe33e531153575427e3570f2695dd71cbe558d4c086d8adc9e"
FFCI_BACKEND = f"Tetrad FfCi 7.6.11-SNAPSHOT via py-tetrad {TETRAD_REVISION}, JPype1 1.6.0"
FFCI_SETTINGS = (
    "Native FfCi defaults using declared column types, including its continuous-only delegate; "
    "one-hot categorical features, 10 XY and 100 Z features, ridge 1, gamma null, native seed; "
    "new test and dataset per query"
)


@lru_cache(maxsize=1)
def _backend():
    try:
        installed = version("JPype1")
    except PackageNotFoundError as error:
        raise ImportError("FFCI requires JPype1==1.6.0") from error
    if installed != "1.6.0":
        raise ImportError(f"FFCI requires JPype1==1.6.0, found {installed}")
    import jpype

    jar_name = os.environ.get("CI_BENCHMARK_FFCI_JAR")
    if not jar_name or not Path(jar_name).is_file():
        raise ImportError("Set CI_BENCHMARK_FFCI_JAR to the pinned Tetrad JAR")
    jar = Path(jar_name).resolve()
    with jar.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != TETRAD_SHA256:
            raise ImportError("FFCI Tetrad JAR does not match the pinned SHA-256")
    if jpype.isJVMStarted():
        raise RuntimeError("FFCI requires initializing the JVM with the pinned Tetrad JAR")
    try:
        jpype.startJVM("-XX:ActiveProcessorCount=1", "-Xmx512m", classpath=[str(jar)])
    except jpype.JVMNotFoundException as error:
        raise ImportError("FFCI requires a Java 21 runtime") from error
    return jpype, jpype.JPackage("edu.cmu.tetrad"), jpype.JPackage("java")


def _dataset(x, y, z, *, binary=None, column_types=None):
    n, width = len(x), z.shape[1] + 2
    if column_types is not None:
        columns = tuple(encoded_columns(x, y, z, column_types))
    else:
        flags = (False,) * width if binary is None else binary
        columns = tuple(
            (values.astype(np.int32) if is_binary else values, 2 if is_binary else None)
            for values, is_binary in zip((x, y, *z.T), flags, strict=True)
        )
    jpype, tetrad, java = _backend()
    variables = java.util.ArrayList()
    for index, (_, levels) in enumerate(columns):
        name = f"V{index}"
        if levels is not None:
            variables.add(tetrad.data.DiscreteVariable(name, levels))
        else:
            variables.add(tetrad.data.ContinuousVariable(name))

    if any(levels is not None for _, levels in columns):
        doubles = jpype.JArray(jpype.JDouble, 2)([None] * width)
        integers = jpype.JArray(jpype.JInt, 2)([None] * width)
        for i, (values, levels) in enumerate(columns):
            if levels is not None:
                integers[i] = jpype.JArray(jpype.JInt)(values)
            else:
                doubles[i] = jpype.JArray(jpype.JDouble)(values)
        box = tetrad.data.MixedDataBox(variables, n, doubles, integers)
    else:
        data = np.column_stack(tuple(values for values, _ in columns))
        box = tetrad.data.DoubleDataBox(jpype.JArray(jpype.JDouble, 2)(data))
    return tetrad, tetrad.data.BoxDataSet(box, variables), variables, java.util.HashSet(variables.subList(2, width))


def _query_pvalue(test, variables, conditioning):
    result = test.checkIndependence(variables.get(0), variables.get(1), conditioning)
    return float(result.getPValue())


def run_ffci(x, y, z, _rng, _truth, *, binary=None, column_types=None):
    tetrad, dataset, variables, conditioning = _dataset(x, y, z, binary=binary, column_types=column_types)
    return _query_pvalue(tetrad.search.test.FfCi(dataset), variables, conditioning)
