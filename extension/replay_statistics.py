"""Capture the pinned procedures' statistics before native calibration."""

from dataclasses import replace
import re
import sys

import numpy as np

from ci_benchmark.ffci_adapter import _backend, _dataset
from ci_benchmark.mixed_backends import _mrcit, run_mrcit
from ci_benchmark.runner import seed_for
from .replay_data import SAWTOOTH_SD


ORACLE_METHODS = ("ffci_tetrad", "mrcit_author")
_STATISTIC_LINE = re.compile(r"\bstat\s*=\s*([0-9.eE+-]+)")


class _StatisticFound(Exception):
    pass


def _mrcit_score(query, seed, native):
    _, tester = _mrcit()
    core = tester.fit.__globals__["RCIT_core"].__code__
    before = sys.gettrace()
    statistic = None

    def trace_core(frame, event, _argument):
        nonlocal statistic
        if "Sta" in frame.f_locals:
            statistic = float(frame.f_locals["Sta"])
            if not native:
                raise _StatisticFound()
        return trace_core

    def trace_calls(frame, event, _argument):
        return trace_core if frame.f_code is core and event == "call" else None

    pvalue = None
    sys.settrace(trace_calls)
    try:
        pvalue = run_mrcit(query.x, query.y, query.z, np.random.default_rng(seed), None, column_types=query.types)
    except _StatisticFound:
        pass
    finally:
        sys.settrace(before)
    if statistic is None or not np.isfinite(statistic):
        raise ValueError("the pinned MRCIT conditional core did not provide a statistic")
    return statistic, pvalue


def _ffci_score(query, _seed, _native):
    _, tetrad, java = _backend()
    _, dataset, variables, conditions = _dataset(query.x, query.y, query.z, column_types=query.types)
    logger = tetrad.util.TetradLogger.getInstance()
    buffer = java.io.ByteArrayOutputStream()
    previous = logger.isLogging()
    logger.addOutputStream(buffer)
    logger.setLogging(True)
    try:
        test = tetrad.search.test.FfCi(dataset)
        test.setVerbose(True)
        result = test.checkIndependence(variables.get(0), variables.get(1), conditions)
        logger.flush()
    finally:
        logger.removeOutputStream(buffer)
        logger.setLogging(previous)
    matches = _STATISTIC_LINE.findall(str(buffer.toString()))
    if len(matches) != 1:
        raise ValueError("the pinned Tetrad logger did not report one raw FFCI statistic")
    return float(matches[0]), float(result.getPValue())


def score(method, query, seed, native=True):
    return {"ffci_tetrad": _ffci_score, "mrcit_author": _mrcit_score}[method](query, seed, native)


def oracle_call(method, query, feature_seed, draw_seed, draws):
    if query.x_mean is None or draws <= 0:
        raise ValueError("oracle CRT requires the known conditional X law and positive draws")
    observed, native_p = score(method, query, feature_seed)
    rng = np.random.default_rng(draw_seed)
    simulated = np.empty(draws)
    for draw in range(draws):
        replacement = rng.normal(query.x_mean, SAWTOOTH_SD)
        simulated[draw], _ = score(method, replace(query, x=replacement), feature_seed, native=False)
    if not np.isfinite(observed) or not np.isfinite(simulated).all() or not 0 <= native_p <= 1:
        raise ValueError("invalid native p-value or raw score")
    exceedances = int(np.count_nonzero(simulated >= observed))
    return {
        "pvalue": (1 + exceedances) / (1 + draws), "native_pvalue": native_p,
        "statistic": observed, "resamples": draws, "exceedances": exceedances,
        "resample_median": float(np.median(simulated)),
    }


def feature_seed(suite, case, split, replicate, method):
    # Reuse feature randomization across the four sawtooth cases and CRT draws.
    case_key = "sawtooth" if case["source"] == "sawtooth" else case["id"]
    return seed_for("replay-features", suite["seed"], case_key, split, replicate, method)
