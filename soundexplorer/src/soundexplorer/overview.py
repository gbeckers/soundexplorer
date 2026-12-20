"""Qt-independent inputs and outputs for display overviews.

A provider prepares a fresh job for each request. The browser runs the job on
its reader thread and polls its status from the GUI thread. Measurements and
playback never consume these summaries.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import numpy as np

import sound
from sound import Extent, Sound

from ._scan import Scan

__all__ = [
    "ChannelOverview",
    "OverviewJob",
    "OverviewProvider",
    "OverviewRequest",
    "OverviewResult",
    "OverviewStatus",
    "complete_overview",
    "progressive_overview",
]


@dataclass(frozen=True)
class OverviewRequest:
    """One view on a borrowed Sound.

    Columns divide the half-open frame interval evenly. Channels are zero-based
    and ordered as displayed. The window has nfft frames and the transform
    length is nfft times padding. No display colours or calibration are applied.
    """

    sound: Sound
    start: float
    stop: float
    width: int
    channels: tuple[int, ...] = (0,)
    nfft: int = 1024
    padding: int = 1

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.stop <= self.sound.nframes or self.width < 1:
            raise ValueError("Invalid overview frame range or width")
        if not self.channels or any(
            not 0 <= c < self.sound.nchannels for c in self.channels
        ):
            raise ValueError("Invalid overview channels")
        if self.nfft < 2 or self.padding < 1:
            raise ValueError("Invalid overview window length or padding")

    @property
    def coverage(self) -> tuple[Extent, ...]:
        """Defined frame ranges of the entire Sound, independent of sampling."""
        return self.sound.coverage

    def gap_columns(self) -> np.ndarray:
        """True only where the entire half-open column lacks defined samples."""
        edges = self.edges
        # An extent intersects [a, b) if it starts before b and ends after a.
        begun = np.searchsorted(
            [e.start for e in self.coverage], edges[1:], side="left"
        )
        ended = np.searchsorted(
            [e.stop for e in self.coverage], edges[:-1], side="right"
        )
        return begun == ended

    def covered_at(self, frame: float) -> bool:
        """Whether the recording has defined audio at this frame position."""
        ranges = self.coverage
        i = bisect_right(ranges, frame, key=lambda e: e.start)
        return i > 0 and frame < ranges[i - 1].stop

    @property
    def edges(self) -> np.ndarray:
        """Column boundaries in fractional recording frames."""
        return np.linspace(self.start, self.stop, self.width + 1)

    @property
    def frequencies(self) -> np.ndarray:
        """Centres of the one-sided FFT bins in Hz."""
        return np.fft.rfftfreq(self.nfft * self.padding, 1 / self.sound.samplerate)


@dataclass(frozen=True)
class OverviewStatus:
    """Cheap progress report, independent of the recording's coverage.

    Increment version when a new result is available. Set ready when a first
    preview can replace the previous picture. A finished job is always ready.
    Progress is the fraction of planned work performed, from zero to one.
    Sampled describes the plan, even when the work is finished. Providers
    using a fixed number of windows per column can report that number too.
    """

    version: int
    ready: bool
    done: bool
    progress: float
    sampled: bool
    windows_per_column: int | None = None
    #: Underlying grid spacing, including when only some rows are sampled.
    hop_frames: int | None = None
    #: Visible portions of defined extents with no spectral centre.
    missed_extents: int = 0
    #: True when drawing precomputed summaries. Independent of sampling.
    cached: bool = False


@dataclass(frozen=True, eq=False)
class ChannelOverview:
    """Linear mean and peak bin powers (columns, bins), and waveform extrema.

    A unit-amplitude bin-centred sinusoid at an interior bin gives unit peak
    power. Low and high are one normalized sample minimum and maximum per
    column. Use the result counts to identify populated columns.
    """

    mean: np.ndarray
    peak: np.ndarray
    low: np.ndarray
    high: np.ndarray


@dataclass(frozen=True, eq=False)
class OverviewResult:
    """A stable snapshot in request channel order, with shared column counts.

    Count gives the number of contributing windows. Providers that only
    know availability can supply a boolean mask instead, with True for a
    populated column. The same applies to sample_count. Visited records
    whether a column has been inspected. Neither quantity determines whether audio
    exists there. Consult the request's coverage for that. Providers must
    leave published arrays unchanged as computation continues.
    """

    channels: tuple[ChannelOverview, ...]
    count: np.ndarray
    visited: np.ndarray
    #: Independent waveform counts. When omitted, use window availability.
    sample_count: np.ndarray | None = None

    def validate(self, request: OverviewRequest) -> None:
        """Check layout without traversing the spectral data."""
        column = (request.width,)
        spectrum = (request.width, request.nfft * request.padding // 2 + 1)
        if len(self.channels) != len(request.channels):
            raise ValueError("Overview channel count does not match request")
        if self.count.shape != column or self.visited.shape != column:
            raise ValueError("Overview column counts or flags do not match request")
        if self.sample_count is not None and self.sample_count.shape != column:
            raise ValueError("Overview sample counts do not match request")
        for channel in self.channels:
            if channel.mean.shape != spectrum or channel.peak.shape != spectrum:
                raise ValueError("Overview spectrum does not match request")
            if channel.low.shape != column or channel.high.shape != column:
                raise ValueError("Overview waveform does not match request")


class OverviewJob(Protocol):
    """One cancellable computation. Status and result must be safe during run."""

    def run(self, stop: Callable[[], bool]) -> bool:
        """Compute on the worker thread. Return False when stop requests cancellation."""
        ...

    def status(self) -> OverviewStatus:
        """Report progress without copying the picture."""
        ...

    def result(self) -> OverviewResult | None:
        """Return a stable snapshot, or None if no preview is available yet."""
        ...


OverviewProvider = Callable[[OverviewRequest], OverviewJob]


class _LegacyJob(Scan):
    def status(self) -> OverviewStatus:
        with self._lock:
            return OverviewStatus(
                version=self.version,
                ready=self.first_round_done,
                done=self.done,
                progress=self.progress,
                sampled=not self.exact,
                windows_per_column=self.nwindows,
            )

    def result(self) -> OverviewResult:
        snapshots = self.snapshots()
        return OverviewResult(
            tuple(ChannelOverview(s.mean, s.peak, s.low, s.high) for s in snapshots),
            snapshots[0].count,
            snapshots[0].visited,
        )


def progressive_overview(request: OverviewRequest) -> OverviewJob:
    """Use the complete grid at close zoom and sample it for long views.

    With sound 0.2.0 or a legacy window shorter than four frames, retain
    the earlier view-relative scanner.
    """
    if hasattr(sound, "Spectrogram") and request.nfft >= 4:
        from ._complete import GridJob

        return GridJob(request, progressive=True)
    return _LegacyJob(
        request.sound,
        request.start,
        request.stop,
        request.width,
        channels=request.channels,
        nfft=request.nfft,
        padding=request.padding,
    )


def complete_overview(request: OverviewRequest) -> OverviewJob:
    """Scan every defined sample and every valid fixed-grid spectral centre.

    Requires a version of sound providing Spectrogram. The window length
    is request.nfft (at least four frames), with the default quarter-window hop.
    """
    from ._complete import GridJob

    return GridJob(request, progressive=False)
