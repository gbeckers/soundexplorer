"""Blockwise, fixed-grid display summaries independent of Qt."""

from __future__ import annotations

import math
from collections.abc import Callable
from threading import Lock

import numpy as np

import sound

from .overview import ChannelOverview, OverviewRequest, OverviewResult, OverviewStatus


class CompleteJob:
    """Process covered time in order, skipping even very long recording gaps."""

    def __init__(self, request: OverviewRequest) -> None:
        # Keep the default browser usable with sound 0.2.0.
        spectrogram = getattr(sound, "Spectrogram", None)
        if spectrogram is None:
            raise ImportError(
                "Complete overviews require sound with Spectrogram support"
            )
        self._spec = spectrogram(
            request.sound, window_frames=request.nfft, padding=request.padding
        )
        self._request = request
        self._edges = request.edges
        self._lock = Lock()
        self._status = OverviewStatus(
            0, False, False, 0.0, False, hop_frames=self._spec.grid.hop_frames
        )

    def status(self) -> OverviewStatus:
        with self._lock:
            return self._status

    def result(self) -> OverviewResult | None:
        with self._lock:
            if not self._status.ready:
                return None
            count = self._count.copy()
            samples = self._samples.copy()
            total = self._total.copy()
            peak = self._peak.copy()
            low = self._low.copy()
            high = self._high.copy()
            visited = self._edges[:-1] < self._through

        total /= np.maximum(count, 1)[:, None, None]
        low[samples == 0] = high[samples == 0] = 0
        channels = tuple(
            ChannelOverview(total[:, :, i], peak[:, :, i], low[:, i], high[:, i])
            for i in range(len(self._request.channels))
        )
        return OverviewResult(channels, count, visited, samples)

    def run(self, stop: Callable[[], bool]) -> bool:
        if stop():
            return False
        r = self._request
        shape = (r.width, len(r.channels))
        self._total = np.zeros((r.width, len(r.frequencies), len(r.channels)))
        self._peak = np.zeros_like(self._total)
        self._count = np.zeros(r.width, dtype=np.int64)
        self._samples = np.zeros_like(self._count)
        self._low = np.full(shape, np.inf)
        self._high = np.full(shape, -np.inf)
        hop = self._spec.grid.hop_frames
        step = 256 * hop
        missed = 0
        for extent in r.coverage:
            if extent.start >= r.stop:
                break
            start = max(r.start, extent.start)
            end = min(r.stop, extent.stop)
            if start >= end:
                continue
            has_centre = False
            for first in range(math.floor(start), math.ceil(end), step):
                if stop():
                    return False
                last = min(first + step, math.ceil(end))
                block = self._spec.read_frames(first, last - first, r.channels)
                use = block.valid & (block.centres >= start) & (block.centres < end)
                centres = block.centres[use]
                has_centre |= bool(centres.size)
                if last >= end and not has_centre:
                    missed += 1
                columns = np.searchsorted(self._edges, centres, side="right") - 1
                cols, indices, counts = np.unique(
                    columns, return_index=True, return_counts=True
                )
                power = block.power[use]
                sums = np.add.reduceat(power, indices, axis=0)
                peaks = np.maximum.reduceat(power, indices, axis=0)
                if stop():
                    return False
                wave_cols, sizes, lows, highs = self._waveform(
                    max(first, math.ceil(start)), last
                )
                with self._lock:
                    self._count[cols] += counts
                    self._total[cols] += sums
                    self._peak[cols] = np.maximum(self._peak[cols], peaks)
                    self._samples[wave_cols] += sizes
                    self._low[wave_cols] = np.minimum(self._low[wave_cols], lows)
                    self._high[wave_cols] = np.maximum(self._high[wave_cols], highs)
                    self._publish(min(last, end), missed)
        with self._lock:
            self._publish(r.stop, missed, done=True)
        return True

    def _publish(self, through: float, missed: int, done: bool = False) -> None:
        r = self._request
        self._through = through
        self._status = OverviewStatus(
            version=self._status.version + 1,
            ready=True,
            done=done,
            progress=(through - r.start) / (r.stop - r.start),
            sampled=False,
            hop_frames=self._spec.grid.hop_frames,
            missed_extents=missed,
        )

    def _waveform(
        self, first: int, last: int
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Reduce samples by integer frame position, independently of window support."""
        r = self._request
        samples = r.sound.read_frames(first, last - first, r.channels)
        if not np.isfinite(samples).all():
            raise ValueError("Nonfinite sample in overview waveform")
        # Each half-open column starts at its first integer frame.
        boundaries = np.clip(np.ceil(self._edges).astype(np.int64), first, last)
        sizes = np.diff(boundaries)
        cols = np.flatnonzero(sizes)
        indices = boundaries[cols] - first
        lows = np.minimum.reduceat(samples, indices, axis=0).astype(np.float64)
        highs = np.maximum.reduceat(samples, indices, axis=0).astype(np.float64)
        fmt = r.sound.sample_format
        if fmt.kind == "pcm":
            scale = 2 ** (fmt.bits - 1)
            for values in (lows, highs):
                if fmt.unsigned:
                    values -= scale
                values /= scale
        return cols, sizes[cols], lows, highs
