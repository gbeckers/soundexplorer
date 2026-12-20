"""Statistics of linear power in equally spaced bins."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike

from ._arrays import Array, Result, masses, result, scaled


def _spectrum(power: ArrayLike, axis: int) -> Array:
    bins = masses(power, axis, "power")
    if len(bins) < 2:
        raise ValueError("a spectrum requires at least two bins")
    return bins


def spectral_entropy(power: ArrayLike, axis: int = 0) -> Result:
    """Shannon entropy of bin power fractions divided by log(bin count).

    Supply finite nonnegative linear powers along axis. Returns one value
    per spectrum from zero (one occupied bin) to one (uniform power).
    Silent spectra give NaN.
    """
    bins = scaled(_spectrum(power, axis))
    total = bins.sum(axis=0)
    fractions = bins / np.where(total > 0, total, 1.0)
    logs = np.log(fractions, where=fractions > 0, out=np.zeros_like(fractions))
    entropy = -(fractions * logs).sum(axis=0) / np.log(len(bins))
    return result(np.where(total > 0, np.minimum(entropy, 1.0), np.nan))


def spectral_flatness(power: ArrayLike, axis: int = 0) -> Result:
    """Ten times log10 of geometric over arithmetic mean bin power, in dB.

    Supply finite nonnegative linear powers along axis. Silence gives NaN.
    A zero bin in an otherwise occupied spectrum gives negative infinity.
    """
    bins = _spectrum(power, axis)
    peak = bins.max(axis=0)
    # Subtract logs instead of logging ratios that could underflow to zero.
    with np.errstate(divide="ignore"):
        relative_logs = np.log(bins) - np.log(np.where(peak > 0, peak, 1.0))
        log_mean = np.log(np.mean(scaled(bins), axis=0))
    ratio = relative_logs.mean(axis=0) - np.where(peak > 0, log_mean, 0.0)
    return result(
        np.where(peak > 0, np.minimum(ratio, 0.0) * (10 / np.log(10)), np.nan)
    )
