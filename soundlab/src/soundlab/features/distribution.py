"""Moments and discrete quantiles on explicit coordinates."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from ._arrays import Array, Result, masses, real, result, scaled


@dataclass(frozen=True, eq=False)
class WeightedMoments:
    """Population moments. Variance has squared coordinate units.

    Skewness and excess kurtosis are dimensionless.
    """

    mean: Result
    variance: Result
    skewness: Result
    kurtosis: Result


def _distribution(
    coordinates: ArrayLike, weights: ArrayLike, axis: int
) -> tuple[Array, Array]:
    w = masses(weights, axis, "weights")
    x = real(coordinates, "coordinates")
    if x.ndim == 1:
        x = x.reshape((x.size,) + (1,) * (w.ndim - 1))
    elif x.ndim == w.ndim:
        x = np.moveaxis(x, axis, 0)
    else:
        raise ValueError(
            "coordinates must be a vector or have the same rank as weights"
        )
    if len(x) != len(w) or not np.all(np.isfinite(x)):
        raise ValueError("supply one finite coordinate per weight along axis")
    return np.broadcast_to(x, w.shape), w


def weighted_moments(
    coordinates: ArrayLike, weights: ArrayLike, axis: int = 0
) -> WeightedMoments:
    """Summarize a distribution with finite nonnegative weights along axis.

    Coordinates may be a shared vector or a matching grid with singleton
    batch dimensions allowed. Zero total weight gives four NaNs. A point
    mass has zero variance and undefined skewness and excess kurtosis.
    """
    x, w = _distribution(coordinates, weights, axis)
    mass = scaled(w)
    total = mass.sum(axis=0)
    probability = mass / np.where(total > 0, total, np.nan)

    # Work in offsets from an occupied point to retain small differences
    # on a large coordinate baseline and give identical points zero spread.
    origin = np.take_along_axis(x, mass.argmax(axis=0, keepdims=True), axis=0)[0]
    offset = np.where(mass > 0, x, origin) - origin
    center = (probability * offset).sum(axis=0)
    deviation = offset - center
    variance = (probability * deviation**2).sum(axis=0)
    z = deviation / np.where(variance > 0, np.sqrt(variance), np.nan)
    # Apply probability before taking higher powers. A rare point can
    # have a huge z score even when its weighted fourth moment fits.
    third = probability * z * z * z
    return WeightedMoments(
        mean=result(origin + center),
        variance=result(variance),
        skewness=result(third.sum(axis=0)),
        kurtosis=result((third * z).sum(axis=0) - 3),
    )


def weighted_quantiles(
    coordinates: ArrayLike,
    weights: ArrayLike,
    quantiles: ArrayLike = (0.25, 0.5, 0.75),
    axis: int = 0,
) -> Result:
    """Discrete inverse-CDF quantiles in coordinate units, without interpolation.

    Coordinate and weight shapes follow weighted_moments. A scalar level
    removes axis. A vector of levels adds a leading dimension. Levels zero
    and one select the lowest and highest positive-mass coordinates.
    A distribution with no mass yields NaN for every level.
    """
    x, w = _distribution(coordinates, weights, axis)
    q = real(quantiles, "quantiles")
    if q.ndim > 1 or not np.all((q >= 0) & (q <= 1)):
        raise ValueError("quantiles must be a scalar or vector of levels in [0, 1]")
    output = np.full(q.shape + w.shape[1:], np.nan)
    for index in np.ndindex(w.shape[1:]):
        column = (slice(None), *index)
        positive = w[column] > 0
        if not positive.any():
            continue
        points = x[column][positive]
        order = np.argsort(points)
        weights_sorted = w[column][positive][order]
        # Preserve exact integer CDF boundaries when the sum fits.
        if weights_sorted.max() >= np.finfo(float).max / len(order):
            weights_sorted /= weights_sorted.max()
        cumulative = np.cumsum(weights_sorted)
        positions = np.searchsorted(cumulative / cumulative[-1], q)
        positions = np.where(q == 1, len(order) - 1, positions)
        output[(Ellipsis, *index)] = points[order[positions]]
    return result(output)
