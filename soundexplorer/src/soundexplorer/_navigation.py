"""Bounds in frames and Hz for navigation, selection and playback."""

from __future__ import annotations

from dataclasses import dataclass

# Fewest frames per column: zooming in stops here.
_MIN_SPAN = 1 / 20
# How many times less than all frequencies can be shown.
_MOST_BAND_ZOOM = 200.0


@dataclass(frozen=True)
class Selection:
    """A part of a sound: frames ``[start, stop)`` between two frequencies."""

    start: float
    stop: float
    low: float  # Hz
    high: float


def frame_range(
    start: float, stop: float, nframes: float, columns: int
) -> tuple[float, float]:
    """Fit the view to the recording while preserving its span where possible."""
    length = min(max(stop - start, _MIN_SPAN * columns, 1.0), nframes)
    start = min(max(start, 0.0), nframes - length)
    return start, start + length


def frequency_band(
    low: float, high: float, nyquist: float
) -> tuple[float, float] | None:
    """Fit the displayed band to the available frequencies. None means all."""
    span = min(max(high - low, nyquist / _MOST_BAND_ZOOM), nyquist)
    low = min(max(low, 0.0), nyquist - span)
    return None if span >= nyquist else (low, low + span)


def clipped_selection(
    start: float, stop: float, low: float, high: float, nframes: int, nyquist: float
) -> Selection | None:
    """Clip both ends independently, allowing a drag in either direction."""
    start, stop = sorted(min(max(f, 0.0), nframes) for f in (start, stop))
    low, high = sorted(min(max(f, 0.0), nyquist) for f in (low, high))
    if stop > start and high > low:
        return Selection(start, stop, low, high)
    return None


def playback_page(
    start: float, stop: float, before: float | None, frame: float | None, end: float
) -> tuple[float, float] | None:
    """Follow a playhead crossing the right edge, unless playback has ended."""
    if before is None or frame is None or not start <= before < stop <= frame < end:
        return None
    span = stop - start
    # After a long gap, resume at the next audible frame.
    left = stop if frame < stop + span else frame
    return left, left + span
