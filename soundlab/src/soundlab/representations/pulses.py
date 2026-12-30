"""Pulses detected as peaks of an amplitude envelope."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from ._arrays import Array, number, readonly
from .envelope import AmplitudeEnvelope


@dataclass(frozen=True)
class PulseCandidate:
    """A prominent in-target peak, with time in seconds and relative prominence."""

    time: float
    prominence: float
    flatness_db: float
    status: Literal["accepted", "flatness", "spacing"]


@dataclass(frozen=True, eq=False)
class Pulses:
    """One read-only vector of target-relative pulse times (s) per channel."""

    times: tuple[Array, ...]
    envelope: AmplitudeEnvelope
    candidates: tuple[tuple[PulseCandidate, ...], ...] = ()

    @property
    def envelope_times(self) -> Array:
        """Window centres in seconds, including any margin context."""
        return self.envelope.times


def detect_pulses(
    envelope: AmplitudeEnvelope,
    *,
    min_interval_ms: float = 40,
    prominence: float = 0.3,
    min_flatness_db: float | None = None,
) -> Pulses:
    """Find peaks in each channel. Separation rounds to the nearest whole hop.

    Prominence is a fraction of the maximum in-target amplitude. The first
    and last envelope frames cannot be peaks. Requires soundlab[pulses].

    With min_flatness_db set, the envelope must include flatness. Only
    prominent peaks meeting the inclusive threshold compete for spacing.
    In this mode candidates records each prominent peak per channel and
    its outcome. With None, keep the original spacing-before-prominence rule.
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
    if min_flatness_db is not None:
        min_flatness_db = number(min_flatness_db, "min_flatness_db")
        if min_flatness_db > 0:
            raise ValueError("min_flatness_db must be at most 0")
        if envelope.flatness_db is None:
            raise ValueError("compute the envelope with include_flatness=True")
    distance = max(
        1, round(interval / 1000 * envelope.samplerate / envelope.hop_frames)
    )
    inside = (envelope.times >= 0) & (envelope.times < envelope.duration)
    # SciPy applies height before distance, so context peaks cannot displace
    # a target peak. The full envelope remains available for prominence.
    minimum = None if inside.all() else np.where(inside, 0.0, np.inf)
    times = []
    candidates: list[tuple[PulseCandidate, ...]] = []
    for index, channel in enumerate(envelope.values.T):
        top = channel[inside].max(initial=0.0)
        if top == 0:
            times.append(readonly([]))
            if min_flatness_db is not None:
                candidates.append(())
            continue
        if min_flatness_db is not None:
            assert envelope.flatness_db is not None
            flatness = envelope.flatness_db[:, index]
            prominent, props = find_peaks(
                channel, height=minimum, prominence=prominence * top
            )
            # Keep the original waveform intact for plateau detection and
            # let SciPy resolve spacing only among eligible peak centres.
            eligible = np.full(channel.shape, np.inf)
            passing = prominent[flatness[prominent] >= min_flatness_db]
            eligible[passing] = 0
            peaks, _ = find_peaks(channel, height=eligible, distance=distance)
            accepted = set(peaks)
            decisions = []
            for i, value in zip(prominent, props["prominences"], strict=True):
                status: Literal["accepted", "flatness", "spacing"]
                if i in accepted:
                    status = "accepted"
                elif flatness[i] >= min_flatness_db:
                    status = "spacing"
                else:
                    status = "flatness"
                decisions.append(
                    PulseCandidate(
                        float(envelope.times[i]),
                        float(value / top),
                        float(flatness[i]),
                        status,
                    )
                )
            candidates.append(tuple(decisions))
        elif minimum is None:
            # Preserve the original Notelab normalization and rounding.
            peaks, _ = find_peaks(
                channel / top, prominence=prominence, distance=distance
            )
        else:
            peaks, _ = find_peaks(
                channel, height=minimum, prominence=prominence * top, distance=distance
            )
        times.append(readonly(envelope.times[peaks]))
    return Pulses(tuple(times), envelope, tuple(candidates))
