"""Run Ramsey's Tetrad FFCI at its native defaults."""

from functools import lru_cache
from hashlib import file_digest
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path

import numpy as np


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


def run_ffci(x, y, z, _rng, _truth, *, binary=None):
    data = np.column_stack((x, y, z))
    n, width = data.shape
    if binary is None:
        binary = (False,) * width
    jpype, tetrad, java = _backend()
    variables = java.util.ArrayList()
    for index, is_binary in enumerate(binary):
        name = f"V{index}"
        if is_binary:
            variables.add(tetrad.data.DiscreteVariable(name, 2))
        else:
            variables.add(tetrad.data.ContinuousVariable(name))

    if any(binary):
        doubles = jpype.JArray(jpype.JDouble, 2)([None] * width)
        integers = jpype.JArray(jpype.JInt, 2)([None] * width)
        for i, is_binary in enumerate(binary):
            if is_binary:
                integers[i] = jpype.JArray(jpype.JInt)(data[:, i].astype(np.int32))
            else:
                doubles[i] = jpype.JArray(jpype.JDouble)(data[:, i])
        box = tetrad.data.MixedDataBox(variables, n, doubles, integers)
    else:
        box = tetrad.data.DoubleDataBox(jpype.JArray(jpype.JDouble, 2)(data))
    test = tetrad.search.test.FfCi(tetrad.data.BoxDataSet(box, variables))
    conditioning = java.util.HashSet(variables.subList(2, width))
    result = test.checkIndependence(variables.get(0), variables.get(1), conditioning)
    return float(result.getPValue())
