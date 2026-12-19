"""Declared observed types, in X, Y, Z order."""

import numpy as np


def validate_types(column_types, width):
    types = tuple(column_types)
    if len(types) != width or any(kind not in {"continuous", "nominal", "ordinal"} for kind in types):
        raise ValueError("declare continuous, nominal or ordinal for each column in X, Y, Z order")
    return types


def encoded_columns(x, y, z, column_types):
    """Preserve level equality and ordinal rank before any common float conversion."""
    for values, kind in zip((x, y, *z.T), column_types, strict=True):
        if kind == "continuous":
            yield values.astype(float, copy=False), None
        else:
            levels, codes = np.unique(values, return_inverse=True)
            yield codes.astype(np.int32, copy=False), len(levels)
