"""Recording ownership and background workers for scanning and saving."""

from __future__ import annotations

import math
import threading
from bisect import bisect_right
from collections.abc import Callable
from pathlib import Path

import numpy as np

from sound import Sound, WriteResult, open_sound

from ._scan import Scan
from .overview import OverviewJob, OverviewRequest


class Source:
    """Where the readers of a panel get the recording from.

    The picture, the measurements, the player and the saver each read in a
    thread of their own. Of a file each opens a Sound for itself, and closes
    it. A Sound that was handed over is read by all of them, and is left open:
    it is not the panel's to close.

    A tool that reads the recording itself does the same: :meth:`open` once,
    and :meth:`close` on this same source when it is done or when the panel
    shows something else.
    """

    def __init__(self, path: Path | None = None, sound: Sound | None = None) -> None:
        self.path, self.sound = path, sound

    def open(self) -> Sound:
        """A Sound to read the recording from, for one reader."""
        if self.sound is not None:
            return self.sound
        assert self.path is not None
        return open_sound(self.path)

    def close(self, sound: Sound) -> None:
        """Let go of a Sound that :meth:`open` gave."""
        if sound is not self.sound:
            sound.close()

    @property
    def name(self) -> str:
        """What to call the recording, in a title."""
        if self.path is not None:
            return self.path.name
        path = getattr(self.sound, "path", None)
        return Path(path).name if path else type(self.sound).__name__

    @property
    def save_stem(self) -> Path:
        """Folder and beginning of the name of a file to save a part in."""
        path = self.path or getattr(self.sound, "path", None)
        if not path:
            return Path.cwd() / "sound"
        path = Path(path)
        stem = path.name.removesuffix(".sound.yaml")
        return path.with_name(Path(stem).stem if stem == path.name else stem)


class _DetailJob:
    """Read the visible samples before starting the overview on the same thread."""

    def __init__(self, request: OverviewRequest, overview: OverviewJob) -> None:
        self.request = request
        self.overview = overview
        self.samples: np.ndarray | None = None

    def run(self, stop: Callable[[], bool]) -> bool:
        r = self.request
        first, end = math.ceil(r.start), math.ceil(r.stop)
        # One row per integer frame. NaNs break the trace at recording gaps.
        samples = np.full((end - first, len(r.channels)), np.nan)
        coverage = r.coverage
        i = bisect_right(coverage, first, key=lambda e: e.stop)
        while i < len(coverage) and coverage[i].start < end:
            if stop():
                return False
            extent = coverage[i]
            lo, hi = max(first, extent.start), min(end, extent.stop)
            data = r.sound.read_frames(lo, hi - lo, r.channels)
            if not np.isfinite(data).all():
                raise ValueError("Nonfinite sample in detailed waveform")
            samples[lo - first : hi - first] = data
            i += 1
        fmt = r.sound.sample_format
        if fmt.kind == "pcm":
            scale = 2 ** (fmt.bits - 1)
            if fmt.unsigned:
                samples -= scale
            samples /= scale
        self.samples = samples
        return not stop() and self.overview.run(stop)


class _Worker(threading.Thread):
    """Runs scans one at a time; a new one makes it drop the one it is on.

    All reading of a sound happens here, so the sound is never read by two
    threads at once.
    """

    def __init__(self) -> None:
        super().__init__(daemon=True, name="sound-browser-scan")
        self._wake = threading.Condition()
        self._next: Scan | OverviewJob | _DetailJob | None = None
        self._closing = False
        #: Why the last scan stopped, if it failed.
        self.error = ""
        self.start()

    def submit(self, scan: Scan | OverviewJob | _DetailJob) -> None:
        with self._wake:
            self.error = ""
            self._next = scan
            self._wake.notify()

    def stop(self) -> None:
        """End the thread; returns once it reads no more."""
        with self._wake:
            self._closing = True
            self._wake.notify()
        self.join()

    def run(self) -> None:
        while True:
            with self._wake:
                while self._next is None and not self._closing:
                    self._wake.wait()
                scan, self._next = self._next, None
                if self._closing or scan is None:
                    return
            try:
                scan.run(lambda: self._next is not None or self._closing)
            except Exception as e:  # anything a broken file can throw
                with self._wake:
                    if self._next is None and not self._closing:
                        self.error = str(e) or type(e).__name__


class _Stopped(Exception):
    """Saving was stopped by the user."""


class _Saver(threading.Thread):
    """Writes a stretch of a recording to a new file, away from the window.

    It reads from what ``source`` gives it. ``done`` and ``total`` say how far it
    is; when it has ended, ``error`` says what went wrong, if anything, and
    ``stopped`` whether that was :meth:`stop`.
    """

    def __init__(
        self,
        source: Source,
        target: Path,
        start: int,
        stop: int,
        *,
        fill: float | None,
        overwrite: bool,
        check_destination: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(daemon=True)
        self.source, self.target = source, target
        self.frames = (start, stop)
        self.fill, self.overwrite = fill, overwrite
        self._check_destination = check_destination
        self.result: WriteResult | None = None
        self.done, self.total = 0, stop - start
        self.error = ""
        self.stopped = False
        self._stop_asked = threading.Event()

    def stop(self) -> None:
        self._stop_asked.set()

    def _progress(self, done: int, total: int) -> None:
        self.done = done
        if self._stop_asked.is_set():
            raise _Stopped
        # The first block is staged under sound's paired-save lock. Check the
        # confirmed files here, then sound guards them through publication.
        if self._check_destination is not None:
            self._check_destination()
            self._check_destination = None

    def run(self) -> None:
        try:
            sound = self.source.open()
            try:
                self.result = sound.write(
                    self.target,
                    *self.frames,
                    fill=self.fill,
                    overwrite=self.overwrite,
                    progress=self._progress,
                )
            finally:
                self.source.close(sound)
        except _Stopped:
            self.stopped = True
        except Exception as e:  # anything a file or a disk can throw
            self.error = str(e) or type(e).__name__
