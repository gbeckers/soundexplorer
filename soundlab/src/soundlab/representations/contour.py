"""Time series of acoustic measurements."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ._arrays import Array, number, readonly
from .spectrogram import Spectrogram


@dataclass(frozen=True, eq=False)
class Contour:
    """Observations in (time, channel) order at target-relative times in seconds."""

    times: Array
    values: Array
    unit: str

    @property
    def timeaxis(self) -> int:
        """Index of the time axis in values."""
        return 0

    @property
    def channelaxis(self) -> int:
        """Index of the channel axis in values."""
        return 1

    def __post_init__(self) -> None:
        if (
            self.times.ndim != 1
            or self.values.ndim != 2
            or len(self.times) != len(self.values)
        ):
            raise ValueError("expected one time per contour row")
        object.__setattr__(self, "times", readonly(self.times))
        object.__setattr__(self, "values", readonly(self.values))


def _band(spg: Spectrogram, low: float | None, high: float | None) -> tuple[int, int]:
    frequencies = spg.frequencies
    start = 0 if low is None else int(frequencies.searchsorted(number(low, "low")))
    stop = (
        len(frequencies)
        if high is None
        else int(frequencies.searchsorted(number(high, "high"), side="right"))
    )
    if start >= stop:
        raise ValueError("frequency range contains no bins")
    return start, stop


def peak_frequency(
    spg: Spectrogram, *, low: float | None = None, high: float | None = None
) -> Contour:
    """Select the strongest bin in each window and channel, optionally within inclusive Hz bounds.

    Ties select the lowest frequency. A silent search band gives NaN.
    This measures a spectral peak without interpolation or pitch tracking.
    """
    return _peaks(spg, *_band(spg, low, high))


def _peaks(spg: Spectrogram, start: int, stop: int) -> Contour:
    power = spg.psd[:, start:stop, :]
    indices = power.argmax(axis=1)
    maxima = np.take_along_axis(power, indices[:, None, :], axis=1)[:, 0, :]
    values = np.where(maxima > 0, spg.frequencies[start + indices], np.nan)
    return Contour(spg.times, values, "Hz")
