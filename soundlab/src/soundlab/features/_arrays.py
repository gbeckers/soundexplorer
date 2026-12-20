"""Shared input checks and output ownership for numerical summaries."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

Array = NDArray[np.float64]
Result = float | Array


def result(values: ArrayLike) -> Result:
    """Return one number or an array backed by immutable storage."""
    data = np.asarray(values, dtype=np.float64)
    if not data.ndim:
        return float(data)
    return np.frombuffer(data.tobytes(), dtype=np.float64).reshape(data.shape)


def real(values: ArrayLike, name: str) -> Array:
    data = np.asarray(values)
    if data.dtype.kind not in "iuf":
        raise ValueError(f"{name} must be real numbers")
    return data.astype(np.float64, copy=False)


def masses(values: ArrayLike, axis: int, name: str) -> Array:
    data = real(values, name)
    if not data.ndim:
        raise ValueError(f"{name} must have at least one dimension")
    data = np.moveaxis(data, axis, 0)
    if not len(data):
        raise ValueError(f"{name} axis cannot be empty")
    if not np.all(np.isfinite(data)) or np.any(data < 0):
        raise ValueError(f"{name} must be finite and nonnegative")
    return data


def scaled(data: Array) -> Array:
    """Bound each mass by one before summing, leaving silent columns zero."""
    peak = data.max(axis=0)
    return data / np.where(peak > 0, peak, 1.0)
