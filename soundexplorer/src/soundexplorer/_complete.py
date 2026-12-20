"""Blockwise, fixed-grid display summaries independent of Qt."""

from __future__ import annotations

import math
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import replace
from threading import Lock

import numpy as np

import sound

from ._scan import _spread
from .overview import ChannelOverview, OverviewRequest, OverviewResult, OverviewStatus

_BUDGET = 32
_BATCH = 64

# Power, waveform sample count, minimum and maximum for one selected row.
_Window = tuple[np.ndarray, int, np.ndarray, np.ndarray]


class GridJob:
    """Pool either all fixed-grid spectra or a stratified sample of them."""

    def __init__(self, request: OverviewRequest, *, progressive: bool) -> None:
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
        hop = self._spec.grid.hop_frames
        # First grid row at or beyond each fractional column boundary.
        phase = (request.nfft % 2) * 0.5
        self._rows = np.ceil((self._edges - phase) / hop).astype(np.int64)
        sampled = progressive and bool(np.any(np.diff(self._rows) > 2 * _BUDGET))
        self._lock = Lock()
        self._status = OverviewStatus(
            version=0,
            ready=False,
            done=False,
            progress=0.0,
            sampled=sampled,
            windows_per_column=_BUDGET if sampled else None,
            hop_frames=hop,
        )

    def status(self) -> OverviewStatus:
        with self._lock:
            return self._status

    def result(self) -> OverviewResult | None:
        with self._lock:
            if not self._status.version:
                return None
            count = self._count.copy()
            samples = self._samples.copy()
            total = self._total.copy()
            peak = self._peak.copy()
            low = self._low.copy()
            high = self._high.copy()
            visited = self._visited.copy()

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
        self._visited = np.zeros(r.width, dtype=bool)
        if self._status.sampled:
            return self._sample(stop)
        return self._complete(stop)

    def _complete(self, stop: Callable[[], bool]) -> bool:
        r = self._request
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
        self._visited[: np.searchsorted(self._edges, through)] = True
        self._status = OverviewStatus(
            version=self._status.version + 1,
            ready=True,
            done=done,
            progress=(through - r.start) / (r.stop - r.start),
            sampled=False,
            hop_frames=self._spec.grid.hop_frames,
            missed_extents=missed,
        )

    def _sample(self, stop: Callable[[], bool]) -> bool:
        """Visit one disjoint group of grid rows per column in each round."""
        r = self._request
        hop = self._spec.grid.hop_frames
        rng = np.random.default_rng(0)
        sizes = np.diff(self._rows)
        columns = np.arange(r.width)
        # Distribute the first preview across the view even on slow media.
        interleaved = np.concatenate([columns[i::8] for i in _spread(8)])
        edges = np.ceil(self._edges).astype(np.int64)
        for turn, stratum in enumerate(_spread(_BUDGET)):
            first = self._rows[:-1] + sizes * stratum // _BUDGET
            end = self._rows[:-1] + sizes * (stratum + 1) // _BUDGET
            rows = rng.integers(first, end)
            # Disjoint waveform intervals avoid counting overlapping samples
            # twice. The outermost intervals end at the actual column edges.
            starts = first * hop if stratum else edges[:-1]
            stops = end * hop if stratum + 1 < _BUDGET else edges[1:]
            order = columns if turn else interleaved
            for offset in range(0, r.width, _BATCH):
                batch = np.sort(order[offset : offset + _BATCH])
                if stop():
                    return False
                updates = self._sample_batch(batch, rows, starts, stops)
                if stop():
                    return False
                with self._lock:
                    for col, (power, n, low, high) in updates:
                        self._count[col] += 1
                        self._total[col] += power
                        self._peak[col] = np.maximum(self._peak[col], power)
                        if n:
                            self._samples[col] += n
                            self._low[col] = np.minimum(self._low[col], low)
                            self._high[col] = np.maximum(self._high[col], high)
                    self._visited[batch] = True
                    completed = offset + len(batch)
                    self._status = replace(
                        self._status,
                        version=self._status.version + 1,
                        ready=turn > 0 or completed == r.width,
                        done=turn + 1 == _BUDGET and completed == r.width,
                        progress=(turn + completed / r.width) / _BUDGET,
                    )
        return True

    def _sample_batch(
        self, batch: np.ndarray, rows: np.ndarray, starts: np.ndarray, stops: np.ndarray
    ) -> list[tuple[int, _Window]]:
        """Gather spectra and waveform extrema without reading the audio twice."""
        updates: list[tuple[int, _Window]] = []
        if not hasattr(self._spec, "read_rows"):
            # Earlier fixed-grid versions only accept audio frame intervals.
            hop = self._spec.grid.hop_frames
            for col in batch:
                window = self._sample_window(
                    int(rows[col]) * hop, int(starts[col]), int(stops[col])
                )
                if window is not None:
                    updates.append((int(col), window))
            return updates

        block = self._spec.read_rows(
            rows[batch], self._request.channels, return_samples=True
        )
        power = block.power
        # Samples are already in amplitude units. Restrict each waveform
        # to its stratum, excluding NaNs marking boundary extension.
        left = np.maximum(0, starts[batch] - block.starts)
        right = np.minimum(self._request.nfft, stops[batch] - block.starts)
        for i in np.flatnonzero(block.valid):
            samples = block.samples[i, left[i] : right[i]]
            if block.partial[i]:
                # All selected channels share the same coverage.
                samples = samples[np.isfinite(samples[:, 0])]
            if len(samples):
                low, high = samples.min(axis=0), samples.max(axis=0)
            else:
                low = high = np.empty(0)
            updates.append((int(batch[i]), (power[i], len(samples), low, high)))
        return updates

    def _sample_window(self, anchor: int, lo: int, hi: int) -> _Window | None:
        """Read a single row and its waveform on older versions of sound."""
        r = self._request
        coverage = r.coverage
        i = bisect_right(coverage, anchor, key=lambda e: e.stop)
        if i == len(coverage) or coverage[i].start > anchor:
            return None
        # One integer frame selects exactly one grid centre for either parity.
        block = self._spec.read_frames(anchor, 1, r.channels)
        power = block.power[0]
        start = int(block.starts[0])
        lo = max(lo, start, coverage[i].start)
        hi = min(hi, start + r.nfft, coverage[i].stop)
        if lo >= hi:
            # An odd-length window can have its half-frame centre inside
            # the view while the integer anchor lies just outside.
            return power, 0, np.empty(0), np.empty(0)
        samples = r.sound.read_frames(lo, hi - lo, r.channels)
        low = samples.min(axis=0).astype(np.float64)
        high = samples.max(axis=0).astype(np.float64)
        self._normalize(low, high)
        return power, hi - lo, low, high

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
        self._normalize(lows, highs)
        return cols, sizes[cols], lows, highs

    def _normalize(self, lows: np.ndarray, highs: np.ndarray) -> None:
        fmt = self._request.sound.sample_format
        if fmt.kind == "pcm":
            scale = 2 ** (fmt.bits - 1)
            for values in (lows, highs):
                if fmt.unsigned:
                    values -= scale
                values /= scale
