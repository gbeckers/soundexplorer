"""Pulses detected as peaks of an amplitude envelope."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ._arrays import Array, number, readonly
from .envelope import AmplitudeEnvelope


@dataclass(frozen=True, eq=False)
class Pulses:
    """One read-only vector of target-relative pulse times (s) per channel."""

    times: tuple[Array, ...]
    envelope: AmplitudeEnvelope

    @property
    def envelope_times(self) -> Array:
        """Window centres in seconds, including any margin context."""
        return self.envelope.times


def detect_pulses(
    envelope: AmplitudeEnvelope, *, min_interval_ms: float = 40, prominence: float = 0.3
) -> Pulses:
    """Find peaks in each channel. Separation rounds to the nearest whole hop.

    Prominence is a fraction of the maximum in-target amplitude. The first
    and last envelope frames cannot be peaks. Requires soundlab[pulses].
    """
    try:
        from scipy.signal import find_peaks
    except ImportError as exc:
        raise ImportError(
            'Install the pulse tools with pip install "soundlab[pulses]"'
        ) from exc

    interval = number(min_interval_ms, "min_interval_ms")
    prominence = number(prominence, "prominence")
    if interval < 0 or not 0 < prominence <= 1:
        raise ValueError("need min_interval_ms >= 0 and 0 < prominence <= 1")
    distance = max(
        1, round(interval / 1000 * envelope.samplerate / envelope.hop_frames)
    )
    inside = (envelope.times >= 0) & (envelope.times < envelope.duration)
    # SciPy applies height before distance, so context peaks cannot displace
    # a target peak. The full envelope remains available for prominence.
    minimum = None if inside.all() else np.where(inside, 0.0, np.inf)
    times = []
    for channel in envelope.values.T:
        top = channel[inside].max(initial=0.0)
        if top == 0:
            times.append(readonly([]))
            continue
        if minimum is None:
            # Preserve the original Notelab normalization and rounding.
            peaks, _ = find_peaks(
                channel / top, prominence=prominence, distance=distance
            )
        else:
            peaks, _ = find_peaks(
                channel, height=minimum, prominence=prominence * top, distance=distance
            )
        times.append(readonly(envelope.times[peaks]))
    return Pulses(tuple(times), envelope)
