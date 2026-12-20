"""Descriptive statistics for observations at known times."""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np
from numpy.typing import ArrayLike

from ._arrays import Array, Result, real, result


@dataclass(frozen=True, eq=False)
class ContourStatistics:
    """Population summaries, linear quantiles and changes of a contour.

    Times of extrema are fractions of the supplied duration. Slope and
    rates have value units per second. Variance has squared value units.
    All other fields have the original value units.
    """

    mean: Result
    var: Result
    sd: Result
    min: Result
    max: Result
    q10: Result
    q25: Result
    q50: Result
    q75: Result
    q90: Result
    iqr: Result
    start: Result
    end: Result
    delta: Result
    slope: Result
    max_trel: Result
    min_trel: Result
    rate_mean: Result
    rate_sd: Result
    absrate_mean: Result


def _summarize(times: Array, observations: Array, duration: float) -> dict[str, float]:
    indices = np.flatnonzero(~np.isnan(observations))
    if not indices.size:
        return {}
    t = times[indices]
    y = observations[indices]
    q10, q25, q50, q75, q90 = np.quantile(y, [0.1, 0.25, 0.5, 0.75, 0.9])
    lowest, highest = y.argmin(), y.argmax()
    variance = y.var()
    summary = dict(
        mean=y.mean(),
        var=variance,
        sd=np.sqrt(variance),
        min=y[lowest],
        max=y[highest],
        min_trel=t[lowest] / duration,
        max_trel=t[highest] / duration,
        start=y[0],
        end=y[-1],
        q10=q10,
        q25=q25,
        q50=q50,
        q75=q75,
        q90=q90,
        iqr=q75 - q25,
    )
    if y.size > 1:
        summary["delta"] = y[-1] - y[0]
        # Least-squares slope with an intercept, using all observed points.
        dt = t - t[0]
        dt -= dt.mean()
        summary["slope"] = np.dot(dt, y - y.mean()) / np.dot(dt, dt)
        adjacent = np.diff(indices) == 1
        if adjacent.any():
            rates = np.diff(y)[adjacent] / np.diff(t)[adjacent]
            summary.update(
                rate_mean=rates.mean(),
                rate_sd=rates.std(),
                absrate_mean=np.abs(rates).mean(),
            )
    return summary


def contour_statistics(
    times: ArrayLike, values: ArrayLike, duration: float, axis: int = 0
) -> ContourStatistics:
    """Summarize each contour along axis using shared times in seconds.

    Times are finite, strictly increasing and relative to the target start.
    Duration is the positive target length in seconds. NaNs mark missing
    estimates. Infinite values are invalid. Local rates require adjacent
    observations. Undefined statistics give NaN independently per contour.
    """
    t = real(times, "times")
    data = real(values, "values")
    length = real(duration, "duration")
    if length.ndim or not np.isfinite(length) or length <= 0:
        raise ValueError("duration must be a finite positive scalar")
    if t.ndim != 1 or not np.all(np.isfinite(t)) or np.any(t[1:] <= t[:-1]):
        raise ValueError("times must be a finite strictly increasing vector")
    if not data.ndim or np.any(np.isinf(data)):
        raise ValueError("values must be an array without infinities")
    data = np.moveaxis(data, axis, 0)
    if len(t) != len(data):
        raise ValueError("times and values must match along the contour axis")
    shape = data.shape[1:]
    outputs = {
        field.name: np.full(shape, np.nan) for field in fields(ContourStatistics)
    }
    for index in np.ndindex(shape):
        summary = _summarize(t, data[(slice(None), *index)], float(length))
        for name, value in summary.items():
            outputs[name][index] = value
    return ContourStatistics(**{name: result(array) for name, array in outputs.items()})
