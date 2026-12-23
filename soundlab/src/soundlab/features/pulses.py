"""Per-channel summaries of pulse times."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ._arrays import Array, real


@dataclass(frozen=True, eq=False)
class PulseStatistics:
    """One count, rate (Hz) and population interval deviation (s) per channel."""

    count: NDArray[np.int64]
    rate: Array
    interval_sd: Array


def pulse_statistics(times: Sequence[ArrayLike]) -> PulseStatistics:
    """Summarize one increasing vector of pulse times in seconds per channel.

    Pass ``pulses.times`` or a sequence of vectors from another detector.
    Rate is the reciprocal of the mean interval, undefined below two pulses.
    The population SD of intervals needs at least three pulses. Undefined
    values are NaN.
    """
    counts, rates, deviations = [], [], []
    for channel in times:
        t = real(channel, "times")
        if t.ndim != 1 or not np.all(np.isfinite(t)) or np.any(np.diff(t) <= 0):
            raise ValueError("each channel needs a finite, strictly increasing vector")
        n = len(t)
        counts.append(n)
        rates.append((n - 1) / (t[-1] - t[0]) if n >= 2 else np.nan)
        deviations.append(np.std(np.diff(t)) if n >= 3 else np.nan)
    return PulseStatistics(
        np.frombuffer(np.asarray(counts, dtype=np.int64).tobytes(), dtype=np.int64),
        np.frombuffer(np.asarray(rates, dtype=np.float64).tobytes()),
        np.frombuffer(np.asarray(deviations, dtype=np.float64).tobytes()),
    )
