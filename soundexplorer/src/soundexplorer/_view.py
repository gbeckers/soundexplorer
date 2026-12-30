"""Interactive oscillogram and spectrogram with selection and annotation overlays."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import timedelta
from typing import Literal, NamedTuple

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QHelpEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPolygonF,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QToolTip, QWidget

from sound import Annotation, Sound, format_duration

from ._navigation import (
    _MIN_SPAN,
    Selection,
    clipped_selection,
    frame_range,
    frequency_band,
)
from ._readers import _DetailJob, _Worker
from ._reference import EVENTS, ReferenceSound
from ._render import (
    _COLORMAPS,
    _COLOURING,
    ViewSettings,
    _Calibration,
    _calibration,
    _Colormap,
    _Picture,
    paint_pictures,
)
from .overview import (
    OverviewJob,
    OverviewProvider,
    OverviewRequest,
    complete_overview,
    progressive_overview,
)

_LEFT, _RIGHT, _BOTTOM, _TOP = 52, 10, 24, 6
_WAVE_HEIGHT, _WAVE_GAP = 64, 6
# Between the channels, if more than one is shown.
_LANE_GAP = 12
# What stands out on all colormaps: edges placed by hand, flags, focal songs.
_HAND = QColor(255, 150, 30)
# Where a box would be split: unlike the colormaps and the edges by hand.
_PREVIEW = QColor(40, 220, 255)
# How near in pixels the pointer must be to a side of the selection to take
# hold of it, and the size of the squares that mark the sides.
_GRAB, _HANDLE = 5, 7
# A new view replaces the stretched old one once its first round is done, or
# after this many seconds if the disk is slow.
_PATIENCE = 0.3
# Minimum seconds between intermediate pictures. Keep polling for completion.
_REDRAW_INTERVAL = 0.15
_TIME_STEPS = (
    (0.000001, 0.000002, 0.000005, 0.00001, 0.00002, 0.00005, 0.0001, 0.0002, 0.0005)
    + (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
    + (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800)
    + (3600, 7200, 10800, 21600, 43200, 86400)
)


def _duration(seconds: float) -> str:
    """A round duration in words: ``"20 ms"``, ``"5 s"``, ``"2 h"``."""
    for unit, name in ((86400, "d"), (3600, "h"), (60, "min"), (1, "s")):
        if seconds >= unit:
            return f"{seconds / unit:g} {name}"
    return f"{seconds * 1000:g} ms"


def _round_duration(most: float) -> float:
    """The longest round duration that is not longer than ``most`` seconds."""
    if most >= 2 * 86400:
        return 86400.0 * math.floor(most / 86400)
    fitting = [step for step in _TIME_STEPS if step <= most]
    if fitting:
        return fitting[-1]
    decade = 10.0 ** math.floor(math.log10(most))
    return max(m for m in (1, 2, 5) if m * decade <= most * (1 + 1e-9)) * decade


def _clock(seconds: float, step: float) -> str:
    """Clock labels down to microseconds for sample inspection."""
    if step < 0.001:
        whole, fraction = divmod(round(seconds * 1_000_000), 1_000_000)
        return f"{_clock(whole, 1)}.{fraction:06d}"
    ms = round(seconds * 1000)
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    if step >= 60:
        return f"{h:d}:{m:02d}"
    if step >= 1:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{h:d}:{m:02d}:{s:02d}.{ms:03d}"


def _nice_step(least: float) -> float:
    """The smallest of 1, 2, 5 × a power of ten that is at least ``least``."""
    power = 10.0 ** math.floor(math.log10(least))
    return next(m * power for m in (1, 2, 5, 10) if m * power >= least)


class _Guide(NamedTuple):
    y: float
    box: QRectF
    text: str


class _Sample(NamedTuple):
    frame: int
    value: float
    point: QPointF


class SpectrogramView(QWidget):
    """Oscillogram and spectrogram of one or more channels of a Sound.

    :attr:`changed` is emitted whenever the view, what is known about it or
    the place of the pointer changes; :meth:`describe` says what is shown.
    :attr:`listened` is emitted when :attr:`played` becomes other channels.
    """

    changed = Signal()
    listened = Signal()
    #: Emitted when a drag with the mouse has made a selection (``True``) or
    #: moved a side of one (``False``), when the button is let go.
    selection_made = Signal(bool)
    #: Frame range drawn in a fixed band without changing the selection.
    reference_made = Signal(float, float)
    #: Emitted with the place of a click that did not move the view.
    clicked = Signal(float, float)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        overview_provider: OverviewProvider | None = None,
    ) -> None:
        super().__init__(parent)
        self.sound: Sound | None = None
        #: The channels shown, from top to bottom; see :meth:`set_channels`.
        self.channels: tuple[int, ...] = (0,)
        #: The one of them last clicked in, which decides what is played; see
        #: :attr:`played`.
        self.channel = 0
        self.settings = ViewSettings()
        self.start = 0.0
        self.stop = 0.0
        #: The frequencies shown, as (lowest, highest) in Hz; ``None`` is all
        #: of them. See :meth:`set_band`.
        self.band: tuple[float, float] | None = None
        self._detail: _DetailJob | None = None
        #: The frame that is heard, shown as a line; see :meth:`set_playhead`.
        self.playhead: float | None = None
        #: What the user has selected; change it with :meth:`select`.
        self.selection: Selection | None = None
        #: The annotations that are drawn; see :meth:`set_annotations`.
        self.annotations: tuple[Annotation, ...] = ()
        # The ids of those that others are parts of.
        self._wholes: frozenset[str] = frozenset()
        #: The one of them that is drawn as chosen, by its index.
        self.highlighted: int | None = None
        #: A box drawn dashed, such as the one a selection was found in.
        self.rough: Selection | None = None
        #: Optional fixed band in Hz for new selections made by dragging.
        self.selection_band: tuple[float, float] | None = None
        self.selection_modifiers = Qt.KeyboardModifier.NoModifier
        self.reference: Selection | None = None
        self._reference_markers = False
        self.reference_channel: int | None = None
        self._reference_band: tuple[float, float] | None = None
        self._reference_start: float | None = None
        #: Parts a box would be split into, drawn in a colour of their own,
        #: and the channel they are of (``None``: of all); see
        #: :meth:`set_preview`.
        self.preview: tuple[Selection, ...] = ()
        self.preview_channel: int | None = None
        #: Optional parent ID for comparing a group of intervals to a preview.
        self.annotation_focus: str | None = None
        #: The channel whose lane alone the selection is drawn in; ``None``:
        #: all lanes, as the selection is of all channels.
        self.selection_channel: int | None = None
        #: How annotations are drawn by their level, for a program that knows
        #: the levels (see :meth:`set_levels`): those of ``span_levels``
        #: as a bar along the top of the spectrogram over a light band, such
        #: as songs; those of ``hatched_levels`` hatched, such as noise; those
        #: of ``hidden_levels`` not at all. A flag is marked in a box by the
        #: letter ``flag_marks`` gives it, or else by its first.
        self.span_levels: frozenset[str] = frozenset()
        self.hatched_levels: frozenset[str] = frozenset()
        self.hidden_levels: frozenset[str] = frozenset()
        self.flag_marks: dict[str, str] = {}
        #: Optional tool-specific box outline. Unstyled boxes are dashed.
        self.annotation_outline: (
            Callable[[Annotation], Literal["solid", "accent"] | None] | None
        ) = None
        # While selecting: where it began (x, y, frame, frequency or None for
        # all frequencies), and whether the pointer has left that place.
        self._selecting: tuple[float, float, float, float | None] | None = None
        self._selecting_moved = False
        # Which of the channels shown a drag began in, counted from the top.
        self._lane = 0
        # Where the pointer is, for a line through all channels.
        self._pointer_x: float | None = None
        self._pointer_y: float | None = None
        # While a side or corner of the selection is dragged: what was
        # selected, the sides in time and frequency that follow the pointer,
        # and how far in pixels they were from it when taken.
        self._adjusting: (
            tuple[Selection, str | None, str | None, float, float] | None
        ) = None
        self._overview_provider = overview_provider
        self.overview_request: OverviewRequest | None = None
        self.scan: OverviewJob | None = None
        self._overview_error = ""
        self._worker: _Worker | None = None
        self._pictures: dict[int, _Picture] = {}  # by channel
        self._shown_version: int | None = None
        self._scan_began = 0.0
        self._last_render = 0.0
        self._drag: tuple[float, float, float] | None = None
        # Where the left button was pressed, while it is.
        self._pressed_at: tuple[float, float] | None = None
        # A drag along a frequency axis: where it began, and the band then.
        self._drag_band: tuple[float, float, float] | None = None

        self.setMinimumSize(320, 240)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._poll = QTimer(self)
        self._poll.setInterval(30)
        self._poll.timeout.connect(self._refresh)
        self._resized = QTimer(self)
        self._resized.setSingleShot(True)
        self._resized.setInterval(80)
        self._resized.timeout.connect(self._rescan)

    # --- what is shown ---------------------------------------------------

    def set_sound(self, sound: Sound | None) -> None:
        """Show all channels of ``sound`` from beginning to end. Clear on ``None``.

        The view reads the sound from a thread of its own until another sound
        is set, and does not close it.
        """
        if self._worker is not None:
            self._worker.stop()
            self._worker = None
        self._poll.stop()
        self.sound = sound
        self.scan = self.overview_request = None
        self._detail = None
        self._shown_version = None
        self._overview_error = ""
        self._pictures = {}
        self.selection = self._selecting = self._adjusting = self.playhead = None
        self.rough = self.highlighted = self.selection_channel = None
        self.annotation_focus = None
        self.preview, self.preview_channel = (), None
        self.set_reference(None)
        self.selection_band = None
        self.selection_modifiers = Qt.KeyboardModifier.NoModifier
        self.channels = tuple(range(sound.nchannels)) if sound is not None else (0,)
        self.channel = 0
        self.start, self.stop = 0.0, float(sound.nframes if sound else 0)
        # The frequencies stay as they were, as far as this sound has them.
        if sound is not None and self.band is not None:
            low, high = self.band
            self.band = None
            self.set_band(low, high)
        if sound is not None and sound.nframes > 0:
            self._worker = _Worker()
            self._rescan()
        self.update()
        self.changed.emit()

    def set_view(self, start: float, stop: float) -> None:
        """Show frames ``[start, stop)``, moved and widened to what is possible."""
        if self.sound is None:
            return

        bounds = frame_range(start, stop, float(self.sound.nframes), self._columns())
        if bounds != (self.start, self.stop):
            self.start, self.stop = bounds
            self._rescan()
            self.update()
            self.changed.emit()

    @property
    def low(self) -> float:
        """The lowest frequency shown, in Hz."""
        return self.band[0] if self.band else 0.0

    @property
    def high(self) -> float:
        """The highest frequency shown, in Hz."""
        if self.band:
            return self.band[1]
        return self.sound.samplerate / 2 if self.sound else 0.0

    def set_band(self, low: float, high: float) -> None:
        """Show the frequencies from ``low`` to ``high`` Hz.

        Moved and widened to what is possible, as :meth:`set_view` does with
        time. It stays so for the sounds that are shown after this one.
        """
        if self.sound is None:
            return
        band = frequency_band(low, high, self.sound.samplerate / 2)
        if band != self.band:
            self.band = band
            if self.settings.auto_levels:
                self._render()  # the highest level in view may be another
            self.update()
            self.changed.emit()

    def zoom_band(self, factor: float, at: float | None = None) -> None:
        """Show ``factor`` times as many frequencies, keeping ``at`` Hz in place."""
        at = (self.low + self.high) / 2 if at is None else at
        self.set_band(at - (at - self.low) * factor, at + (self.high - at) * factor)

    def pan_band(self, fraction: float) -> None:
        """Move the frequencies shown up by ``fraction`` of their span."""
        shift = (self.high - self.low) * fraction
        self.set_band(self.low + shift, self.high + shift)

    def show_all_frequencies(self) -> None:
        self.set_band(0.0, math.inf)

    def zoom(self, factor: float, at: float | None = None) -> None:
        """Show ``factor`` times as much, keeping frame ``at`` where it is."""
        at = (self.start + self.stop) / 2 if at is None else at
        span = self.stop - self.start
        if span > 0:
            factor = max(factor, min(1.0, max(1.0, _MIN_SPAN * self._columns()) / span))
        self.set_view(at - (at - self.start) * factor, at + (self.stop - at) * factor)

    def pan(self, fraction: float) -> None:
        """Move the view by ``fraction`` of its length."""
        shift = (self.stop - self.start) * fraction
        self.set_view(self.start + shift, self.stop + shift)

    def show_all(self) -> None:
        if self.sound is not None:
            self.set_view(0.0, float(self.sound.nframes))

    def select(
        self,
        start: float,
        stop: float,
        low: float = 0.0,
        high: float = math.inf,
    ) -> None:
        """Select the frames and frequencies between the given, in any order.

        What lies outside the sound is left out; nothing is selected if no
        time or no band remains.
        """
        if self.sound is None:
            return
        self.selection = clipped_selection(
            start, stop, low, high, self.sound.nframes, self.sound.samplerate / 2
        )
        self.update()
        self.changed.emit()

    def set_playhead(self, frame: float | None) -> None:
        """Draw a line at ``frame``, or none."""
        old, self.playhead = self.playhead, frame
        if self.stop <= self.start:
            return
        for at in (old, frame):  # only where the line was and is
            if at is not None and self.start <= at <= self.stop:
                self.update(int(self._x_of(at)) - 2, 0, 5, self.height())

    def clear_selection(self) -> None:
        if self.selection is not None:
            self.selection = None
            self.unsetCursor()
            self.update()
            self.changed.emit()

    def zoom_to_selection(self, band: bool = False) -> None:
        """Show the selected time, with a little on both sides.

        With ``band`` also the selected frequencies, if they are not all.
        """
        selection = self.selection
        nyquist = self.sound.samplerate / 2 if self.sound else 0.0
        if band and selection and (selection.low > 0 or selection.high < nyquist):
            margin = 0.05 * (selection.high - selection.low)
            self.set_band(selection.low - margin, selection.high + margin)
        if self.selection is not None:
            margin = 0.05 * (self.selection.stop - self.selection.start)
            self.set_view(self.selection.start - margin, self.selection.stop + margin)

    def set_channel(self, channel: int) -> None:
        """Show one channel alone."""
        self.set_channels((channel,))

    def set_channels(self, channels: Sequence[int]) -> None:
        """Show these channels, one below the other.

        The one that is played stays the same if it is among them.
        """
        channels = tuple(channels) or (0,)
        if channels == self.channels:
            return
        played = self.played
        self.channels = channels
        self._pictures = {c: p for c, p in self._pictures.items() if c in channels}
        self._rescan()
        self.update()
        if self.channel not in channels:
            self.channel = channels[0]
        if self.played != played:
            self.listened.emit()
        self.changed.emit()

    def listen(self, channel: int) -> None:
        """Make ``channel``, one of those shown, the one that is played."""
        if channel != self.channel and channel in self.channels:
            played = self.played
            self.channel = channel
            self.update()
            if self.played != played:
                self.listened.emit()

    @property
    def played(self) -> tuple[int, ...]:
        """The channels that are played: one, or the left and the right one.

        They are two if the settings ask for stereo and more than one channel
        is shown: the one last clicked in and the one below it, or the one
        above it if it is the lowest. The upper one is heard on the left.
        """
        if not self.settings.play_stereo or len(self.channels) < 2:
            return (self.channel,)
        upper = min(self.channels.index(self.channel), len(self.channels) - 2)
        return self.channels[upper : upper + 2]

    @property
    def _picture(self) -> _Picture | None:
        """The picture of the first channel shown."""
        return self._pictures.get(self.channels[0])

    def apply(self, settings: ViewSettings) -> None:
        """Make the picture as ``settings`` say, reading again only if needed."""
        played = self.played
        old, self.settings = self.settings, settings
        changed_provider = (
            self._overview_provider is None and settings.overview != old.overview
        )
        if changed_provider or (settings.nfft, settings.padding) != (
            old.nfft,
            old.padding,
        ):
            self._rescan()
        elif any(getattr(settings, n) != getattr(old, n) for n in _COLOURING):
            self._render()
        self.update()
        if self.played != played:
            self.listened.emit()

    # --- scanning --------------------------------------------------------

    def _columns(self) -> int:
        return max(1, self.width() - _LEFT - _RIGHT)

    def _rescan(self) -> None:
        if self.sound is None or self._worker is None or self.stop <= self.start:
            return
        self.overview_request = OverviewRequest(
            self.sound,
            self.start,
            self.stop,
            self._columns(),
            channels=self.channels,
            nfft=self.settings.nfft,
            padding=self.settings.padding,
        )
        self._shown_version = None
        self._overview_error = ""
        try:
            provider = self._overview_provider
            if provider is None:
                provider = (
                    complete_overview
                    if self.settings.overview == "complete"
                    else progressive_overview
                )
            self.scan = provider(self.overview_request)
        except Exception as e:
            self.scan = None
            self._overview_failed(e)
            return
        self._scan_began = time.monotonic()
        self._detail = None
        if self.stop - self.start <= 2 * self.overview_request.width:
            self._detail = _DetailJob(self.overview_request, self.scan)
        self._worker.submit(self._detail or self.scan)
        self._poll.start()

    def _overview_failed(self, error: Exception) -> None:
        self._overview_error = str(error) or type(error).__name__
        self._poll.stop()
        self._pictures = {}
        self.update()
        self.changed.emit()

    def _refresh(self) -> None:
        """Show what the current job has found since the last look."""
        if self.scan is None:
            self._poll.stop()
            return
        if self._worker is not None and self._worker.error:
            self._overview_failed(RuntimeError(self._worker.error))
            return
        status = self.scan.status()
        now = time.monotonic()
        ready = status.ready or now - self._scan_began > _PATIENCE
        due = self._shown_version is None or now - self._last_render >= _REDRAW_INTERVAL
        if status.done:
            self._poll.stop()
        if (status.done or (ready and due)) and self._shown_version != status.version:
            self._render()
        else:
            # Progress can change without a new picture.
            self.changed.emit()

    def _render(self) -> None:
        scan, request = self.scan, self.overview_request
        if scan is None or request is None or self._overview_error:
            return
        started = time.monotonic()
        status = scan.status()
        try:
            result = scan.result()
            if result is None:
                if status.done:
                    raise ValueError("Completed overview has no result")
                self.changed.emit()
                return
            pictures = paint_pictures(
                request,
                result,
                self.settings,
                self.low,
                self.high,
                status.hop_frames,
                self._detail.samples if self._detail else None,
            )
        except Exception as e:
            self._overview_failed(e)
            return
        self._pictures = pictures
        self._last_render = started
        self._shown_version = status.version
        self.update()
        self.changed.emit()

    def finish(self, timeout: float = 30.0) -> bool:
        """Wait until the view is as good as it gets; returns whether it is."""
        if self._resized.isActive():
            self._resized.stop()
            self._rescan()
        deadline = time.monotonic() + timeout
        while self.scan is not None and time.monotonic() < deadline:
            if self.scan.status().done:
                self._refresh()
                return not self._overview_error
            if self._worker is None or self._worker.error or self._overview_error:
                break
            QApplication.processEvents()
            time.sleep(0.002)
        return False

    # --- describing ------------------------------------------------------

    def describe(self) -> str:
        """One line on what is shown and how good it is."""
        if self._overview_error:
            return f"⚠ {self._overview_error}"
        sound, request = self.sound, self.overview_request
        if sound is None or request is None or self.scan is None:
            return ""
        if self._worker is not None and self._worker.error:
            return f"⚠ {self._worker.error}"
        seconds = (self.stop - self.start) / sound.samplerate
        per_pixel = seconds / request.width
        if self.stop - self.start <= request.width:
            resolution = f"{request.width / (self.stop - self.start):.3g} pixels/frame"
        elif per_pixel >= 1:
            resolution = f"{per_pixel:.3g} s per pixel"
        else:
            resolution = f"{per_pixel * 1000:.3g} ms per pixel"
        status = self.scan.status()
        windows = status.windows_per_column
        quality = "Sampled scan" if status.sampled else "Full scan"
        if status.cached:
            quality = "Cached sampled scan" if status.sampled else "Cached overview"
            if status.hop_frames is not None and not status.sampled:
                quality += f" · grid hop {status.hop_frames} frames"
        elif status.hop_frames is not None and not status.sampled:
            quality = f"Complete overview · hop {status.hop_frames} frames"
        if status.missed_extents:
            quality += f" · visible extents without a window: {status.missed_extents}"
        if status.sampled and windows is not None:
            quality += f" · up to {windows} windows per pixel"
            if status.hop_frames is not None:
                quality += f" · grid hop {status.hop_frames} frames"
        pointer = self.pointer
        # Keep both rows while inspecting samples, even when the pointer leaves.
        # Changing the label height on hover would move the plot under it.
        detail = self._detail is not None
        parts = [pointer] if pointer and not detail else []
        selection = self.selection
        # Not what is already written at the selection itself.
        if selection is not None and not self.settings.selection_labels:
            length = (selection.stop - selection.start) / sound.samplerate
            text = f"selected {format_duration(length)}"
            if selection.low > 0 or selection.high < sound.samplerate / 2:
                text += f", {selection.low / 1000:.2f}–{selection.high / 1000:.2f} kHz"
            parts.append(text)
        duration = (
            format_duration(seconds) if seconds >= 0.01 else f"{seconds * 1000:.4g} ms"
        )
        parts += [f"View duration: {duration}", resolution, quality]
        if status.done and self._shown_version == status.version:
            parts.append("finished")
        elif status.progress >= 1:
            parts.append("finishing")
        else:
            parts.append(f"processing {int(100 * status.progress)}%")
        summary = " · ".join(parts)
        if detail:
            return (
                (pointer or "Point at the waveform to inspect a sample")
                + "\n"
                + summary
            )
        return summary

    # --- geometry --------------------------------------------------------

    def _lanes(self) -> list[tuple[QRectF, QRectF]]:
        """Where the oscillogram and the spectrogram of each channel are."""
        n = len(self.channels)
        room = self.height() - _TOP - _BOTTOM - (n - 1) * _LANE_GAP
        height = max(n, room) / n
        wave = float(_WAVE_HEIGHT)
        if n > 1:  # less of it, to leave the room to the spectrograms
            wave = min(wave, max(16.0, round(0.15 * height)))
        lanes = []
        for lane in range(n):
            top = round(_TOP + lane * (height + _LANE_GAP))
            bottom = round(_TOP + lane * (height + _LANE_GAP) + height)
            plot_top = top + wave + _WAVE_GAP
            lanes.append(
                (
                    QRectF(_LEFT, top, self._columns(), wave),
                    QRectF(_LEFT, plot_top, self._columns(), max(1, bottom - plot_top)),
                )
            )
        return lanes

    def _lane_at(self, y: float) -> int:
        """Which of the channels shown is at height ``y``, or nearest to it."""
        lanes = self._lanes()
        for lane, (_, plot) in enumerate(lanes):
            if y <= plot.bottom() + _LANE_GAP / 2:
                return lane
        return len(lanes) - 1

    def _wave_rect(self, lane: int = 0) -> QRectF:
        return self._lanes()[lane][0]

    def _plot_rect(self, lane: int = 0) -> QRectF:
        return self._lanes()[lane][1]

    def _x_of(self, frame: float) -> float:
        return _LEFT + (frame - self.start) / (self.stop - self.start) * self._columns()

    def frame_at(self, x: float) -> float:
        """Return the fractional frame at widget-local x, extrapolating beyond the plot."""
        return self.start + (x - _LEFT) / self._columns() * (self.stop - self.start)

    def _frequency_at(self, y: float, lane: int = 0) -> float:
        plot = self._plot_rect(lane)
        share = (plot.bottom() - y) / plot.height()
        return self.low + share * (self.high - self.low)

    def _y_of(self, frequency: float, lane: int = 0) -> float:
        plot = self._plot_rect(lane)
        share = (frequency - self.low) / (self.high - self.low)
        return plot.bottom() - share * plot.height()

    def _selection_rect(self, lane: int = 0) -> tuple[float, float, float, float]:
        """Left, right, top and bottom of the selection in a spectrogram."""
        assert self.sound is not None and self.selection is not None
        return (
            self._x_of(self.selection.start),
            self._x_of(self.selection.stop),
            self._y_of(self.selection.high, lane),
            self._y_of(self.selection.low, lane),
        )

    def _sides_at(self, x: float, y: float) -> tuple[str | None, str | None]:
        """The sides of the selection that can be taken hold of at a place.

        Of time ``"start"`` or ``"stop"`` and of frequency ``"low"`` or
        ``"high"``, or ``None``; both at a corner. In an oscillogram there
        are only sides of time.
        """
        if self.sound is None or self.selection is None or self.stop <= self.start:
            return None, None
        lane = self._lane_at(y)
        wave, plot = self._lanes()[lane]
        x0, x1, y0, y1 = self._selection_rect(lane)
        if not (plot.left() <= x <= plot.right() and x0 - _GRAB <= x <= x1 + _GRAB):
            return None, None
        time = None
        if min(abs(x - x0), abs(x - x1)) <= _GRAB:  # the nearest of the two
            time = "start" if abs(x - x0) < abs(x - x1) else "stop"
        if wave.top() <= y <= wave.bottom():
            return time, None
        top, bottom = max(y0, plot.top()) - _GRAB, min(y1, plot.bottom()) + _GRAB
        if not top <= y <= bottom:
            return None, None
        frequency = None
        if min(abs(y - y0), abs(y - y1)) <= _GRAB:
            frequency = "high" if abs(y - y0) < abs(y - y1) else "low"
        return time, frequency

    def _origin(self) -> float:
        """Seconds on the clock at frame 0: time of day, or 0 if unknown."""
        began = self.sound.start_datetime if self.sound else None
        if began is None:
            return 0.0
        midnight = began.replace(hour=0, minute=0, second=0, microsecond=0)
        return (began - midnight) / timedelta(seconds=1)

    # --- painting --------------------------------------------------------

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        palette = self.palette()
        painter.fillRect(self.rect(), palette.window())
        lanes = self._lanes()
        colormap = _COLORMAPS[self.settings.colormap]
        for wave, plot in lanes:
            painter.fillRect(wave, palette.base())
            painter.fillRect(plot, QColor.fromRgb(int(colormap.colors[0])))
        sound = self.sound
        if sound is None or self.stop <= self.start:
            return
        stacked = len(lanes) > 1
        for lane, (wave, plot) in enumerate(lanes):
            channel = self.channels[lane]
            picture = self._pictures.get(channel)
            if picture is not None:
                x0, x1 = self._x_of(picture.start), self._x_of(picture.stop)
                painter.save()
                painter.setClipRect(plot)
                # Blend only when multiple frequency bins share a device pixel.
                visible_bins = (self.high - self.low) / picture.bin_hz
                pixel_height = plot.height() * painter.device().devicePixelRatioF()
                painter.setRenderHint(
                    QPainter.RenderHint.SmoothPixmapTransform,
                    visible_bins > pixel_height,
                )
                # Row centres represent bins, highest first. DC lies half a
                # pixel above the bottom edge, regardless of FFT parity.
                image = picture.image
                painter.drawImage(
                    QRectF(x0, plot.top(), x1 - x0, plot.height()),
                    image,
                    QRectF(
                        0,
                        image.height() - 0.5 - self.high / picture.bin_hz,
                        image.width(),
                        visible_bins,
                    ),
                )
                painter.restore()
                # Oscillograms that are to one scale: it is said once.
                said = self._wave_label(channel, picture)
                above = self.channels[lane - 1] if lane else None
                self._paint_wave(
                    painter,
                    wave,
                    picture,
                    x0,
                    x1,
                    label=""
                    if above is not None and said == self._wave_label(above)
                    else said,
                )
            if self._reference_markers and isinstance(sound, ReferenceSound):
                self._paint_landmarks(painter, wave, plot, lane)
            # Keep saved outlines and labels on top of review proposals.
            if self.preview and self.annotation_focus:
                self._paint_preview(painter, plot, lane)
            if self.settings.annotations and self.annotations:
                self._paint_annotations(painter, plot, lane, colormap)
            if self.rough is not None:
                self._paint_rough(painter, plot, lane, colormap)
            if self.selection is not None and self.selection_channel in (
                None,
                channel,
            ):
                self._paint_selection(painter, wave, plot, lane, colormap)
                # Said once, where it was last worked on.
                if self.settings.selection_labels and channel == self.channel:
                    self._paint_selection_labels(painter, plot, lane, colormap)
            if self.reference and self.reference_channel in (None, channel):
                self._paint_reference(painter, plot, lane, self.reference)
            if self.preview and not self.annotation_focus:  # over the rough selection
                self._paint_preview(painter, plot, lane)
            if lane == 0 and self.settings.scale_bar:
                self._paint_scale_bar(painter, plot, colormap)
            if stacked:
                self._paint_name(painter, plot, channel, colormap)
            if self.playhead is not None and self.start <= self.playhead <= self.stop:
                x = round(self._x_of(self.playhead))
                painter.fillRect(
                    QRectF(x, wave.top(), 1, wave.height()), palette.highlight()
                )
                painter.fillRect(QRectF(x, plot.top(), 1, plot.height()), colormap.ink)
            painter.setPen(palette.windowText().color())
            self._paint_frequency_axis(painter, plot, unit=plot is lanes[-1][1])
        self._paint_time_axis(painter, lanes[-1][1])
        self._paint_guides(painter, lanes, colormap)

    # --- annotations -----------------------------------------------------

    def set_annotations(self, annotations: Sequence[Annotation]) -> None:
        """Draw these annotations in the spectrogram, if the settings say so."""
        self.annotations = tuple(annotations)
        self._wholes = frozenset(a.parent for a in self.annotations if a.parent)
        self.update()

    def _is_span(self, annotation: Annotation) -> bool:
        """Whether it is drawn as a bar over its band: it holds others.

        By its level, if :meth:`set_levels` says so, or because other
        annotations name it as what they are a part of.
        """
        return annotation.level in self.span_levels or (
            bool(annotation.id) and annotation.id in self._wholes
        )

    def describe_annotation(self, index: int) -> str:
        """What an annotation is, in words: its level and label, what it is
        a part of, its flags and its note. ``""`` if there is none such."""
        if not 0 <= index < len(self.annotations):
            return ""
        annotation = self.annotations[index]

        def name(a: Annotation) -> str:
            label = f"“{a.label}”" if a.label else ""
            return " ".join(w for w in (a.level or "annotation", label) if w)

        parts = [name(annotation)]
        if annotation.is_point:
            parts.append(f"point at frame {annotation.start}")
        if annotation.parent:
            whole = next(
                (a for a in self.annotations if a.id == annotation.parent), None
            )
            if whole is not None:
                parts.append(f"part of {name(whole)}")
        count = sum(1 for a in self.annotations if a.parent == annotation.id != "")
        if count:
            parts.append(f"{count} part{'' if count == 1 else 's'}")
        if annotation.flags:
            parts.append(", ".join(sorted(annotation.flags)))
        if annotation.note:
            parts.append(annotation.note)
        return " · ".join(parts)

    def _annotation_rect(self, annotation: Annotation, lane: int) -> QRectF | None:
        """Where ``annotation`` is in the spectrogram of a lane, if it is in view.

        Cut off at the sides of the spectrogram. ``None`` if it is of another
        channel than the lane shows, or wholly out of view.
        """
        sound = self.sound
        if sound is None or self.stop <= self.start:
            return None
        if annotation.channel not in (None, self.channels[lane]):
            return None
        plot = self._plot_rect(lane)
        left = max(self._x_of(annotation.start), plot.left())
        end = annotation.start if annotation.stop is None else annotation.stop
        right = min(self._x_of(end), plot.right())
        top, bottom = plot.top(), plot.bottom()
        if annotation.low is not None and annotation.high is not None:
            top = max(self._y_of(annotation.high * sound.samplerate, lane), top)
            bottom = min(self._y_of(annotation.low * sound.samplerate, lane), bottom)
        if right < left or bottom < top:
            return None
        # Always something to see and to point at.
        return QRectF(left, top, max(right - left, 1.0), max(bottom - top, 1.0))

    def annotation_at(self, x: float, y: float) -> int | None:
        """The annotation that is drawn at a place in the widget, by its index.

        Prefer children of the focused annotation during review, then
        the annotation that takes the least room.
        """
        if not self.settings.annotations or self.sound is None:
            return None
        lane = self._lane_at(y)
        found, best = None, (True, math.inf)
        for index, annotation in enumerate(self.annotations):
            if annotation.level in self.hidden_levels:
                continue
            box = self._annotation_rect(annotation, lane)
            if box is not None and box.adjusted(-2, -2, 2, 2).contains(x, y):
                area = box.width() * box.height()
                rank = (annotation.parent != self.annotation_focus, area)
                if rank < best:
                    found, best = index, rank
        return found

    def set_levels(
        self,
        *,
        span: Iterable[str] = (),
        hatched: Iterable[str] = (),
        hidden: Iterable[str] = (),
        flag_marks: dict[str, str] | None = None,
    ) -> None:
        """Say how annotations of each level are drawn; see the attributes.

        Without this, only what the annotations say themselves is shown: one
        that others are parts of is drawn as a span.
        """
        self.span_levels = frozenset(span)
        self.hatched_levels = frozenset(hatched)
        self.hidden_levels = frozenset(hidden)
        self.flag_marks = dict(flag_marks or {})
        self.update()

    def _paint_annotations(
        self, painter: QPainter, plot: QRectF, lane: int, colormap: _Colormap
    ) -> None:
        line = QColor(colormap.ink)
        line.setAlpha(200)
        backdrop = QColor.fromRgb(int(colormap.colors[0]))
        backdrop.setAlpha(170)
        metrics = painter.fontMetrics()
        painter.save()
        painter.setClipRect(plot)
        # Spans first, so that what lies in them is drawn over them.
        order = sorted(
            range(len(self.annotations)),
            key=lambda i: not self._is_span(self.annotations[i]),
        )
        for index in order:
            annotation = self.annotations[index]
            if annotation.level in self.hidden_levels:
                continue
            box = self._annotation_rect(annotation, lane)
            if box is None:
                continue
            focus = self.annotation_focus
            painter.setOpacity(
                0.32
                if focus
                and focus not in (annotation.id, annotation.parent)
                and self._is_span(annotation)
                else 1.0
            )
            chosen = index == self.highlighted
            if annotation.is_point:
                x = min(box.left(), plot.right() - 0.5)
                painter.setPen(QPen(colormap.ink, 2 if chosen else 1))
                painter.drawLine(QPointF(x, box.top()), QPointF(x, box.bottom()))
                if annotation.label:
                    painter.drawText(
                        QPointF(x + 3, box.top() + metrics.ascent()), annotation.label
                    )
                continue
            if self._is_span(annotation):
                self._paint_span(painter, plot, box, annotation, chosen, colormap)
                continue
            outline = (
                self.annotation_outline(annotation) if self.annotation_outline else None
            )
            if chosen:
                painter.setPen(QPen(colormap.ink, 2))
            elif outline:
                painter.setPen(QPen(_HAND if outline == "accent" else line, 1))
            else:
                painter.setPen(QPen(line, 1, Qt.PenStyle.DashLine))
            if annotation.level in self.hatched_levels:
                hatch = QColor(colormap.ink)
                hatch.setAlpha(70)
                painter.setBrush(QBrush(hatch, Qt.BrushStyle.BDiagPattern))
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))
            if annotation.flags:
                self._paint_flags(painter, box, annotation, backdrop, colormap)
            if not annotation.label:
                continue
            # Its name, inside it at the top, as far as there is room.
            text = metrics.elidedText(
                annotation.label, Qt.TextElideMode.ElideRight, int(box.width()) - 6
            )
            if not text or text == "…" or box.height() < metrics.height() + 2:
                continue
            tag = QRectF(
                box.left() + 1,
                box.top() + 1,
                metrics.horizontalAdvance(text) + 6,
                metrics.height() + 1,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(backdrop)
            painter.drawRect(tag)
            painter.setPen(colormap.ink)
            painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def _paint_span(
        self,
        painter: QPainter,
        plot: QRectF,
        box: QRectF,
        annotation: Annotation,
        chosen: bool,
        colormap: _Colormap,
    ) -> None:
        """A bar along the top of the spectrogram, with the label, over a band."""
        focal = "focal" in annotation.flags
        fill = QColor(_HAND if focal else colormap.ink)
        if (
            annotation.id == self.annotation_focus
            or annotation.level in self.span_levels
        ):
            fill.setAlpha(56 if focal else 34)
        else:
            fill.setAlpha(40 if focal else 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawRect(box)
        metrics = painter.fontMetrics()
        bar = QRectF(box.left(), plot.top(), box.width(), metrics.height() + 2)
        colour = QColor(_HAND if focal else colormap.ink)
        colour.setAlpha(230 if chosen else 140)
        painter.setBrush(colour)
        painter.drawRect(bar)
        if chosen:
            painter.setPen(QPen(colormap.ink, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(box.adjusted(1, 1, -1, -1))
        marks = "".join(self._mark(f) for f in sorted(annotation.flags))
        text = annotation.label + (f" {marks}" if marks else "")
        text = metrics.elidedText(
            text, Qt.TextElideMode.ElideRight, int(bar.width()) - 6
        )
        if text and text != "…":
            ink = QColor.fromRgb(int(colormap.colors[0]))
            painter.setPen(ink)
            painter.drawText(
                bar.adjusted(3, 0, -3, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                text,
            )

    def _mark(self, flag: str) -> str:
        return self.flag_marks.get(flag) or flag[:1].upper()

    def _paint_flags(
        self,
        painter: QPainter,
        box: QRectF,
        annotation: Annotation,
        backdrop: QColor,
        colormap: _Colormap,
    ) -> None:
        """The flags of a box, as letters at its bottom, as far as there is room."""
        metrics = painter.fontMetrics()
        marks = "".join(self._mark(f) for f in sorted(annotation.flags))
        width = metrics.horizontalAdvance(marks) + 4
        if width > box.width() - 2 or box.height() < 2 * metrics.height() + 4:
            return
        tag = QRectF(
            box.right() - width - 1,
            box.bottom() - metrics.height() - 2,
            width,
            metrics.height() + 1,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(backdrop)
        painter.drawRect(tag)
        painter.setPen(_HAND)
        painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, marks)

    def _paint_rough(
        self, painter: QPainter, plot: QRectF, lane: int, colormap: _Colormap
    ) -> None:
        """The rough box, dotted, in the lane of the channel last clicked in."""
        rough = self.rough
        if rough is None or self.channels[lane] != self.channel:
            return
        x0, x1 = self._x_of(rough.start), self._x_of(rough.stop)
        y0, y1 = self._y_of(rough.high, lane), self._y_of(rough.low, lane)
        line = QColor(colormap.ink)
        line.setAlpha(160)
        painter.save()
        painter.setClipRect(plot)
        painter.setPen(QPen(line, 1, Qt.PenStyle.DotLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(x0 + 0.5, y0 + 0.5, x1 - x0 - 1, y1 - y0 - 1))
        painter.restore()

    def set_reference(
        self,
        region: Selection | None,
        channel: int | None = None,
        *,
        draw_band: tuple[float, float] | None = None,
    ) -> None:
        """Show a hatched reference. A draw band directs Shift-drags to it."""
        self.reference = region
        self.reference_channel = channel
        self._reference_band = draw_band
        self._reference_start = None
        self.update()

    def set_reference_markers(self, shown: bool) -> None:
        """Overlay nominal event positions on the built-in reference sound."""
        self._reference_markers = shown
        self.update()

    def _paint_landmarks(
        self, painter: QPainter, wave: QRectF, plot: QRectF, lane: int
    ) -> None:
        painter.save()
        painter.setClipRect(wave.united(plot))
        painter.setPen(QPen(QColor("#00c8b8"), 1, Qt.PenStyle.DashLine))
        for event in EVENTS:
            if event.channel not in (None, self.channels[lane]):
                continue
            start, stop = max(self.start, event.start), min(self.stop, event.stop)
            if start >= stop:
                continue
            for frame in (event.start, event.stop) if event.tones else (event.start,):
                if self.start <= frame < self.stop:
                    x = self._x_of(frame)
                    painter.drawLine(QPointF(x, wave.top()), QPointF(x, plot.bottom()))
            painter.save()
            painter.setClipRect(plot)
            for hz in event.tones:
                slope = ((event.sweep_to or hz) - hz) / (event.stop - event.start)
                first = hz + (start - event.start) * slope
                last = hz + (stop - event.start) * slope
                painter.drawLine(
                    QPointF(self._x_of(start), self._y_of(first, lane)),
                    QPointF(self._x_of(stop), self._y_of(last, lane)),
                )
            painter.restore()
        painter.restore()

    def _paint_reference(
        self, painter: QPainter, plot: QRectF, lane: int, region: Selection
    ) -> None:
        painter.save()
        painter.setClipRect(plot)
        colour = QColor(255, 185, 55)
        painter.setPen(QPen(colour, 2))
        colour.setAlpha(145)
        painter.setBrush(QBrush(colour, Qt.BrushStyle.BDiagPattern))
        x = self._x_of(region.start)
        y = self._y_of(region.high, lane)
        painter.drawRect(
            QRectF(x, y, self._x_of(region.stop) - x, self._y_of(region.low, lane) - y)
        )
        painter.restore()

    def _reference_frame(self, x: float) -> float:
        plot = self._plot_rect()
        return self.frame_at(min(max(x, plot.left()), plot.right()))

    def _paint_preview(self, painter: QPainter, plot: QRectF, lane: int) -> None:
        """The parts a box would be split into: lightly filled, with their
        edges as lines that stand out of the band, to be seen in a narrow one."""
        if self.preview_channel not in (None, self.channels[lane]):
            return
        fill = QColor(_PREVIEW)
        fill.setAlpha(32 if self.annotation_focus else 45)
        painter.save()
        painter.setClipRect(plot)
        painter.setPen(QPen(_PREVIEW, 2))
        out = 6  # pixels the lines stand out of the band
        for part in self.preview:
            x0, x1 = self._x_of(part.start), self._x_of(part.stop)
            y0, y1 = self._y_of(part.high, lane), self._y_of(part.low, lane)
            if self.annotation_focus:
                # The strip also shows very short or adjoining proposals.
                painter.fillRect(
                    QRectF(x0, plot.bottom() - 10, max(1.0, x1 - x0 - 1), 7), _PREVIEW
                )
            painter.fillRect(QRectF(x0 + 1, y0, max(x1 - x0 - 2, 0), y1 - y0), fill)
            for x in (x0, x1):
                painter.drawLine(QPointF(x, y0 - out), QPointF(x, y1 + out))
        painter.restore()

    def set_preview(self, parts: Sequence[Selection], channel: int | None) -> None:
        """Draw ``parts`` as where a box would be split, of ``channel``
        (``None``: of all); none if empty."""
        parts = tuple(parts)
        if (parts, channel) != (self.preview, self.preview_channel):
            self.preview, self.preview_channel = parts, channel
            self.update()

    def set_selection_channel(self, channel: int | None) -> None:
        """Draw the selection only in the lane of ``channel``; ``None``: in all."""
        if channel != self.selection_channel:
            self.selection_channel = channel
            self.update()

    def set_rough(self, rough: Selection | None) -> None:
        """Draw ``rough`` as a dotted box, or none."""
        if rough != self.rough:
            self.rough = rough
            self.update()

    def set_highlighted(self, index: int | None) -> None:
        """Draw the annotation with this index as chosen, or none."""
        if index != self.highlighted:
            self.highlighted = index
            self.update()

    # --- the guides ------------------------------------------------------

    def level_at(self, frame: float, frequency: float, channel: int) -> float | None:
        """The level that the picture shows at a time and frequency, in dB.

        Decibels relative to a sine as large as the recording can hold. It is
        the level of one pixel: of the frequency bin that ``frequency`` is
        in, as the mean or the highest, by the settings, of the windows read
        for that pixel's time. At close zoom, report the spectrum drawn
        across the cell around its centre. Return None in a gap, where no
        spectrum is drawn, or while displaying an earlier view.
        """
        return self._level_readout(frame, frequency, channel)[0]

    def _level_readout(
        self, frame: float, frequency: float, channel: int
    ) -> tuple[float | None, str]:
        """A display level or the reason the pointer has no level."""
        picture, sound = self._pictures.get(channel), self.sound
        request = self.overview_request
        if (
            sound is None
            or request is None
            or not request.start <= frame < request.stop
        ):
            return None, ""
        if not request.covered_at(frame):
            return None, "gap"
        if self._overview_error:
            return None, "unavailable"
        if (
            picture is None
            or self._shown_version is None
            or request.width != self._columns()
        ):
            return None, "updating"
        columns, nbins = picture.level.shape
        share = (frame - picture.start) / (picture.stop - picture.start)
        if not 0 <= share <= 1 or not 0 <= frequency <= sound.samplerate / 2:
            return None, ""
        column = min(int(share * columns), columns - 1)
        if picture.spectrum_source is not None:
            column = picture.spectrum_source[column]
        if not picture.available[column]:
            return None, "no window" if picture.visited[column] else "not inspected"
        row = min(max(round(frequency / picture.bin_hz), 0), nbins - 1)
        return float(picture.level[column, row]), ""

    def calibration(self, channel: int) -> _Calibration | None:
        """What a channel says its samples stand for; see :class:`_Calibration`."""
        return _calibration(self.sound, channel)

    def _guide_text(self, frame: float, frequency: float, channel: int) -> str:
        """Format the displayed level using this channel's reference."""
        text = f"{frequency / 1000:.2f} kHz"
        level, reason = self._level_readout(frame, frequency, channel)
        calibration = self.calibration(channel)
        if level is not None and calibration is not None:
            text += f" · {level + calibration.offset:.1f} dB re {calibration.reference}"
        elif level is not None:
            text += f" · {level:.1f} dB"
        elif reason:
            text += f" · {reason}"
        return text

    def _guides(self) -> list[_Guide]:
        """One crossing per visible channel when pointing at a spectrogram."""
        x, y = self._pointer_x, self._pointer_y
        if not self.settings.guides or x is None or y is None or self.sound is None:
            return []
        lanes = self._lanes()
        source = lanes[self._lane_at(y)][1]
        if not source.contains(x, y) or self.stop <= self.start:
            return []

        # Rounding lane boundaries can give adjacent plots different heights.
        share = (source.bottom() - y) / source.height()
        frequency = self.low + share * (self.high - self.low)
        frame = self.frame_at(x)
        metrics = self.fontMetrics()
        height = metrics.height() + 4
        guides = []
        for channel, (_, plot) in zip(self.channels, lanes, strict=True):
            at_y = plot.bottom() - share * plot.height()
            text = self._guide_text(frame, frequency, channel)
            width = metrics.horizontalAdvance(text) + 10
            # Prefer the upper right of the crossing, keeping labels in their lane.
            left = x + 8 if x + 8 + width <= plot.right() else x - 8 - width
            top = at_y - 8 - height
            if top < plot.top():
                top = min(at_y + 8, plot.bottom() - height)
            box = QRectF(max(plot.left(), left), max(plot.top(), top), width, height)
            guides.append(_Guide(at_y, box, text))
        return guides

    def _paint_guides(
        self,
        painter: QPainter,
        lanes: list[tuple[QRectF, QRectF]],
        colormap: _Colormap,
    ) -> None:
        x, y = self._pointer_x, self._pointer_y
        if x is None or y is None:
            return
        lane = self._lane_at(y)
        sample = self._sample_at(x, y, lane)
        guides = self._guides()
        line = QColor(colormap.ink)
        line.setAlpha(140)
        if self.settings.guides:
            if not guides and not lanes[lane][0].contains(x, y):
                return
            at = round(sample.point.x() if isinstance(sample, _Sample) else x)
            # Keep the guide visible on bright tones as well as the background.
            shadow = QColor(0, 0, 0, 85) if line.red() else QColor(255, 255, 255, 85)
            for wave, plot in lanes:
                painter.fillRect(
                    QRectF(at, wave.top(), 1, wave.height()), self.palette().highlight()
                )
                painter.fillRect(QRectF(at - 1, plot.top(), 3, plot.height()), shadow)
                painter.fillRect(QRectF(at, plot.top(), 1, plot.height()), line)
        elif len(lanes) > 1 and lanes[0][1].left() <= x <= lanes[0][1].right():
            line.setAlpha(110)
            for _, plot in lanes:
                painter.fillRect(QRectF(round(x), plot.top(), 1, plot.height()), line)
        if isinstance(sample, _Sample) and self._sample_dots():
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(self.palette().text().color(), 1))
            painter.setBrush(_HAND)
            painter.drawEllipse(sample.point, 4, 4)
            painter.restore()
        if not guides:
            return
        backdrop = QColor.fromRgb(int(colormap.colors[0]))
        backdrop.setAlpha(190)
        painter.setBrush(backdrop)
        for (_, plot), guide in zip(lanes, guides, strict=True):
            painter.fillRect(QRectF(plot.left(), round(guide.y), plot.width(), 1), line)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(guide.box, 3, 3)
            painter.setPen(colormap.ink)
            painter.drawText(guide.box, Qt.AlignmentFlag.AlignCenter, guide.text)

    def _paint_name(
        self, painter: QPainter, plot: QRectF, channel: int, colormap: _Colormap
    ) -> None:
        """The name of a channel in a corner; lit if it is played.

        Of two that are played, it also says on which side each is heard.
        """
        assert self.sound is not None
        name = self.sound.channel_names[channel]
        played = self.played
        if len(played) == 2 and channel in played:
            name += " · left" if channel == played[0] else " · right"
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(name) + 16
        box = QRectF(plot.right() - width - 10, plot.top() + 10, width, 22)
        box.setHeight(min(box.height(), max(1.0, plot.height() - 12)))
        palette = self.palette()
        if channel in played:
            backdrop = palette.highlight().color()
            ink = palette.highlightedText().color()
        else:
            backdrop = QColor.fromRgb(int(colormap.colors[0]))
            backdrop.setAlpha(170)
            ink = QColor(colormap.ink)
        painter.save()
        painter.setClipRect(plot)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(backdrop)
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(ink)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
        painter.restore()

    def _paint_wave(
        self,
        painter: QPainter,
        wave: QRectF,
        picture: _Picture,
        x0: float,
        x1: float,
        label: str = "",
    ) -> None:
        n = len(picture.low)
        xs = x0 + (np.arange(n) + 0.5) * (x1 - x0) / n
        middle, half = wave.center().y(), wave.height() / 2 - 2
        highs = middle - picture.high / picture.amplitude * half
        lows = middle - picture.low / picture.amplitude * half
        color = self.palette().text().color()
        painter.save()
        # Sample centres can be exactly on the plot boundary. Let the dots
        # extend into the margin without changing the time transform.
        painter.setClipRect(
            wave.adjusted(-3, -1, 3, 1) if picture.samples is not None else wave
        )
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(color)
        painter.setBrush(color)
        if picture.samples is not None:
            self._paint_samples(painter, wave, picture)
        else:
            # Break the trace wherever the column has no waveform data.
            boundaries = np.flatnonzero(
                np.diff(picture.waveform_available, prepend=False, append=False)
            )
            for start, stop in boundaries.reshape(-1, 2):
                if stop == start + 1:
                    painter.drawLine(
                        QPointF(xs[start], highs[start]),
                        QPointF(xs[start], lows[start]),
                    )
                    continue
                outline = [QPointF(xs[i], highs[i]) for i in range(start, stop)]
                outline += [
                    QPointF(xs[i], lows[i]) for i in range(stop - 1, start - 1, -1)
                ]
                painter.drawPolygon(QPolygonF(outline))
        painter.restore()
        if not label:
            return
        label = self._fitted_wave_label(label, picture, wave.height())
        painter.setPen(self.palette().windowText().color())
        painter.drawText(
            QRectF(0, wave.top(), _LEFT - 6, wave.height()),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            label,
        )

    def _sample_dots(self) -> bool:
        return self._columns() > 4 * (self.stop - self.start)

    @staticmethod
    def _sample_scale(wave: QRectF, picture: _Picture) -> float:
        return (wave.height() / 2 - 2) / picture.amplitude

    def _paint_samples(
        self, painter: QPainter, wave: QRectF, picture: _Picture
    ) -> None:
        """Place each vertex at the sample's actual frame, never across a gap."""
        samples = picture.samples
        assert samples is not None
        first = math.ceil(picture.start)
        markers = self._sample_dots()
        middle = wave.center().y()
        scale = self._sample_scale(wave, picture)
        boundaries = np.flatnonzero(
            np.diff(np.isfinite(samples), prepend=False, append=False)
        )
        for start, stop in boundaries.reshape(-1, 2):
            points = [
                QPointF(self._x_of(first + i), middle - samples[i] * scale)
                for i in range(start, stop)
            ]
            if len(points) > 1:
                painter.drawPolyline(QPolygonF(points))
            if markers or len(points) == 1:
                for point in points:
                    painter.drawEllipse(point, 1.8, 1.8)

    def _fitted_wave_label(self, label: str, picture: _Picture, height: float) -> str:
        """``label`` as there is room for it beside an oscillogram.

        A calibrated amount that is too long, such as ``1.2e+05 µPa``, goes
        on two lines, and where there is no room for those it gives way to
        decibels relative to full scale: better that than half a number.
        """
        metrics, room = self.fontMetrics(), _LEFT - 8
        if metrics.horizontalAdvance(label) <= room:
            return label
        value, _, unit = label.partition(" ")
        if (
            unit
            and height >= 2 * metrics.lineSpacing()
            and max(metrics.horizontalAdvance(t) for t in (value, unit)) <= room
        ):
            return f"{value}\n{unit}"
        return f"{20 * math.log10(picture.amplitude):.0f} dB"

    def _wave_label(self, channel: int, picture: _Picture | None = None) -> str:
        """What the height of the oscillogram of ``channel`` stands for.

        The largest sample in view: in decibels relative to full scale, or,
        for a channel that says what it measured, as that.
        """
        picture = picture or self._pictures.get(channel)
        if picture is None:
            return ""
        if picture.samples is not None:
            if not np.isfinite(picture.samples).any():
                return ""
        elif not picture.waveform_available.any():
            return ""
        calibration = self.calibration(channel)
        if calibration is None:
            return f"{20 * math.log10(picture.amplitude):.0f} dB"
        # Short, for the room there is beside it.
        return f"{picture.amplitude * calibration.scale:.2g} {calibration.unit}"

    def _paint_time_axis(self, painter: QPainter, plot: QRectF) -> None:
        assert self.sound is not None
        rate = self.sound.samplerate
        seconds = (self.stop - self.start) / rate
        least = (145 if seconds < 0.01 else 110) * seconds / plot.width()
        step = next((s for s in _TIME_STEPS if s >= least), None)
        if step is None:
            step = 86400.0 * math.ceil(least / 86400)
        origin = self._origin()
        clock = self.sound.start_datetime is not None
        first = origin + self.start / rate
        tick = math.ceil(first / step) * step
        while tick <= first + seconds:
            x = self._x_of((tick - origin) * rate)
            painter.drawLine(QPointF(x, plot.bottom()), QPointF(x, plot.bottom() + 4))
            text = _clock(tick % 86400 if clock else tick, step)
            # Under its tick, but whole and clear of the unit at the sides.
            width = painter.fontMetrics().horizontalAdvance(text)
            left = min(max(x - width / 2, plot.left()), self.width() - width - 2)
            painter.drawText(
                QRectF(left, plot.bottom() + 5, width + 1, _BOTTOM - 5),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                text,
            )
            tick += step

    def _paint_selection(
        self,
        painter: QPainter,
        wave: QRectF,
        plot: QRectF,
        lane: int,
        colormap: _Colormap,
    ) -> None:
        x0, x1, y0, y1 = self._selection_rect(lane)
        painter.save()
        painter.setClipRect(plot)
        fill = QColor(colormap.ink)
        fill.setAlpha(25)
        painter.setBrush(fill)
        painter.setPen(colormap.ink)
        # Half a pixel in, so that the outline is one pixel wide.
        painter.drawRect(QRectF(x0 + 0.5, y0 + 0.5, x1 - x0 - 1, y1 - y0 - 1))
        if self._selecting is None:
            # A square on each side, in the middle of what is seen of it, if
            # there is room for the squares.
            left, right = max(x0, plot.left()), min(x1, plot.right())
            top, bottom = max(y0, plot.top()), min(y1, plot.bottom())
            x, y = (left + right) / 2, (top + bottom) / 2
            handles = []
            if right - left >= 4 * _HANDLE:
                handles += [(x, y0), (x, y1)]
            if bottom - top >= 4 * _HANDLE:
                handles += [(side, y) for side in (x0, x1) if left <= side <= right]
            painter.setBrush(colormap.ink)
            painter.setPen(QColor.fromRgb(int(colormap.colors[0])))
            half = _HANDLE / 2
            for x, y in handles:
                # Whole also where a side is at the edge of the picture.
                x = min(max(x, plot.left() + half), plot.right() - half)
                y = min(max(y, plot.top() + half), plot.bottom() - half)
                painter.drawRect(
                    QRectF(
                        round(x - _HANDLE / 2) + 0.5,
                        round(y - _HANDLE / 2) + 0.5,
                        _HANDLE - 1,
                        _HANDLE - 1,
                    )
                )
        painter.setClipRect(wave)
        fill = self.palette().highlight().color()
        fill.setAlpha(90)
        painter.fillRect(QRectF(x0, wave.top(), x1 - x0, wave.height()), fill)
        painter.restore()

    def _selection_labels(self, lane: int = 0) -> list[tuple[QRectF, str]]:
        """What to write at the selection in a spectrogram, and where.

        When it begins and ends, how long it is, and its highest and lowest
        frequency if it is a band: each near the side that it is of, outside
        the selection if there is room, where it is in the picture and not
        over another. What finds no such place is left out.
        """
        assert self.sound is not None and self.selection is not None
        selection, rate = self.selection, self.sound.samplerate
        plot = self._plot_rect(lane)
        x0, x1, y0, y1 = self._selection_rect(lane)
        if x1 <= plot.left() or x0 >= plot.right():
            return []
        origin, clock = self._origin(), self.sound.start_datetime is not None

        def time(frame: float) -> str:
            seconds = frame / rate
            step = 1e-6 if self._detail else 0.001
            return _clock((origin + seconds) % 86400 if clock else seconds, step)

        # Where a text can be: before or after a place, above or below one.
        left, right = max(x0, plot.left()), min(x1, plot.right())
        middle = (left + right) / 2
        wanted: list[tuple[str, list[tuple[str, float, str, float]]]] = []
        if x0 >= plot.left():
            places = [("<", x0, "v", y1), (">", x0, "v", y1)]
            places += [("<", x0, "^", y1), (">", x0, "^", y1)]
            wanted.append((time(selection.start), places))
        if x1 <= plot.right():
            places = [(">", x1, "v", y1), ("<", x1, "v", y1)]
            places += [(">", x1, "^", y1), ("<", x1, "^", y1)]
            wanted.append((time(selection.stop), places))
        metrics = self.fontMetrics()
        height = metrics.height() + 2.0
        low, high = selection.low / 1000, selection.high / 1000
        if selection.low <= 0 and selection.high >= rate / 2:
            pass  # all frequencies: nothing to say
        elif y1 - y0 < 2 * height + 8:  # too flat for one above the other
            places = [(">", left, "^", y0), (">", left, "v", y1)]
            places += [("|", middle, "^", y0), ("|", middle, "v", y1)]
            places += [("<", right, "^", y0), ("<", right, "v", y1)]
            # Or beyond the times, if those are above or below it.
            places += [("|", middle, "v", y1 + height + 3)]
            places += [("|", middle, "^", y0 - height - 3)]
            wanted.append((f"{low:.2f} – {high:.2f} kHz", places))
        else:
            places = [("<", left, "v", y0), (">", right, "v", y0)]
            places += [(">", left, "v", y0)]
            wanted.append((f"{high:.2f} kHz", places))
            places = [("<", left, "^", y1), (">", right, "^", y1)]
            places += [(">", left, "^", y1)]
            wanted.append((f"{low:.2f} kHz", places))
        # In words below a minute, so that it is not taken for a time.
        seconds = (selection.stop - selection.start) / rate
        if seconds < 0.001:
            length = f"{seconds * 1e6:.2f} µs"
        elif seconds < 1:
            length = f"{seconds * 1000:.1f} ms"
        elif seconds < 60:
            length = f"{seconds:.3f} s"
        else:
            length = format_duration(seconds)
        places = [("|", middle, "^", y0), ("|", middle, "v", y0)]
        places += [("|", middle, "v", y1), (">", left, "^", y0)]
        # Or beyond what is said of the frequencies of a flat one.
        places += [("|", middle, "^", y0 - height - 3)]
        places += [("|", middle, "v", y1 + height + 3)]
        wanted.append((length, places))

        placed: list[tuple[QRectF, str]] = []
        for text, places in wanted:
            width = metrics.horizontalAdvance(text) + 10.0
            for side, x, level, y in places:
                x = {"<": x - 3 - width, ">": x + 3, "|": x - width / 2}[side]
                y = y - 3 - height if level == "^" else y + 3
                box = QRectF(round(x), round(y), width, height)
                if plot.contains(box) and not any(
                    box.intersects(other) for other, _ in placed
                ):
                    placed.append((box, text))
                    break
        return placed

    def _paint_selection_labels(
        self, painter: QPainter, plot: QRectF, lane: int, colormap: _Colormap
    ) -> None:
        backdrop = QColor.fromRgb(int(colormap.colors[0]))
        backdrop.setAlpha(170)
        painter.save()
        painter.setClipRect(plot)
        for box, text in self._selection_labels(lane):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(backdrop)
            painter.drawRoundedRect(box, 3, 3)
            painter.setPen(colormap.ink)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def _scale_bar(self) -> tuple[float, float]:
        """Seconds that the scale bar stands for, and its length in pixels."""
        assert self.sound is not None
        seconds = (self.stop - self.start) / self.sound.samplerate
        duration = _round_duration(seconds / 5)
        return duration, duration / seconds * self._columns()

    def _paint_scale_bar(
        self, painter: QPainter, plot: QRectF, colormap: _Colormap
    ) -> None:
        duration, length = self._scale_bar()
        text = _duration(duration)
        metrics = painter.fontMetrics()
        width = max(length, metrics.horizontalAdvance(text))
        box = QRectF(
            plot.left() + 10, plot.top() + 10, width + 16, metrics.height() + 20
        )
        backdrop = QColor.fromRgb(int(colormap.colors[0]))
        backdrop.setAlpha(170)
        painter.save()
        painter.setClipRect(plot)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(backdrop)
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(colormap.ink)
        painter.drawText(
            QRectF(box.left(), box.top() + 4, box.width(), metrics.height()),
            Qt.AlignmentFlag.AlignCenter,
            text,
        )
        left, y = box.center().x() - length / 2, box.bottom() - 8
        painter.fillRect(QRectF(left, y - 1, length, 2), colormap.ink)
        for x in (left, left + length - 1):
            painter.fillRect(QRectF(x, y - 4, 1, 8), colormap.ink)
        painter.restore()

    def _paint_frequency_axis(
        self, painter: QPainter, plot: QRectF, unit: bool = True
    ) -> None:
        assert self.sound is not None
        low, high = self.low, self.high
        step = _nice_step(30 * (high - low) / plot.height())
        frequency = math.ceil(low / step - 1e-9) * step
        while frequency <= high + 1e-9 * step:
            y = plot.bottom() - (frequency - low) / (high - low) * plot.height()
            painter.drawLine(QPointF(_LEFT - 4, y), QPointF(_LEFT, y))
            painter.drawText(
                QRectF(0, y - 10, _LEFT - 6, 20),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{frequency / 1000:g}",
            )
            frequency += step
        if not unit:
            return
        painter.drawText(
            QRectF(0, plot.bottom() + 5, _LEFT - 6, _BOTTOM - 5),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            "kHz",
        )

    # --- events ----------------------------------------------------------

    def resizeEvent(self, event: QResizeEvent) -> None:
        if (
            self.overview_request is not None
            and self.overview_request.width != self._columns()
        ):
            self._resized.start()

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta()
        position = event.position()
        control = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        if control or position.x() < _LEFT:
            # Frequencies: with Ctrl, or on their axis. Some systems turn the
            # wheel sideways when a key is held.
            lane = self._lane_at(position.y())
            plot = self._plot_rect(lane)
            y = min(max(position.y(), plot.top()), plot.bottom())
            turned = delta.y() or delta.x()
            if turned and self.sound is not None:
                self.zoom_band(0.75 ** (turned / 120), self._frequency_at(y, lane))
        elif delta.x() or event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.pan(-(delta.x() or delta.y()) / 1200)
        elif delta.y():
            self.zoom(0.75 ** (delta.y() / 120), self.frame_at(event.position().x()))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self.sound is None:
            return
        x, y = event.position().x(), event.position().y()
        if (
            self._reference_band is not None
            and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self._reference_start = self._reference_frame(x)
            return
        self._pressed_at = (x, y)
        lane = self._lane = self._lane_at(y)
        self.listen(self.channels[lane])
        modifiers = event.modifiers()
        time_only = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        if x < _LEFT and not modifiers:  # on a frequency axis
            self._drag_band = (y, self.low, self.high)
            return
        if time_only or modifiers & Qt.KeyboardModifier.ShiftModifier:
            plot = self._plot_rect(lane)
            x = min(max(x, plot.left()), plot.right())
            # With Ctrl and from an oscillogram all frequencies are selected.
            band = not time_only and y >= plot.top()
            frequency = self._frequency_at(y, lane) if band else None
            self.selection_modifiers = modifiers
            self._selecting = (x, y, self.frame_at(x), frequency)
            self._selecting_moved = False
            return
        time, side = self._sides_at(x, y)
        if self.selection is not None and (time or side):
            x0, x1, y0, y1 = self._selection_rect(lane)
            dx = (x0 if time == "start" else x1) - x
            dy = (y0 if side == "high" else y1) - y
            self._adjusting = (self.selection, time, side, dx, dy)
        else:
            self._drag = (x, self.start, self.stop)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._reference_start is not None:
            start, stop = sorted(
                (self._reference_start, self._reference_frame(event.position().x()))
            )
            self._reference_start = None
            self.reference_made.emit(start, stop)
            return
        if self._selecting is not None and not self._selecting_moved:
            self.clear_selection()  # a Shift-click or Ctrl-click
        made = self._selecting is not None and self._selecting_moved
        adjusted = self._adjusting is not None and self.selection != self._adjusting[0]
        x, y = event.position().x(), event.position().y()
        pressed, self._pressed_at = self._pressed_at, None
        click = (
            self._drag is not None
            and pressed is not None
            and abs(x - pressed[0]) < 3
            and abs(y - pressed[1]) < 3
        )
        was_selecting = self._selecting is not None
        self._drag = self._drag_band = self._selecting = self._adjusting = None
        if was_selecting:
            self.update()  # the squares are back
        self._point(x, y)
        if (made or adjusted) and self.selection is not None:
            self.selection_made.emit(made)
        elif click:
            self.clicked.emit(x, y)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.position().x() < _LEFT:  # on a frequency axis
            self.show_all_frequencies()

    def _point(self, x: float, y: float) -> None:
        """Show with the cursor what a drag from here would do."""
        time, frequency = self._sides_at(x, y)
        if x < _LEFT and self.sound is not None:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif time and frequency:
            falling = (time == "start") == (frequency == "high")
            self.setCursor(
                Qt.CursorShape.SizeFDiagCursor
                if falling
                else Qt.CursorShape.SizeBDiagCursor
            )
        elif time:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif frequency:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()

    def _drag_side(self, x: float, y: float) -> None:
        """Move the sides that were taken hold of to the pointer.

        A side that is dragged past the one across becomes that one.
        """
        assert self._adjusting is not None and self.sound is not None
        was, time, frequency, dx, dy = self._adjusting
        plot = self._plot_rect(self._lane)
        start, stop, low, high = was.start, was.stop, was.low, was.high
        if time is not None:
            at = self.frame_at(min(max(x + dx, plot.left()), plot.right()))
            at = min(max(at, 0.0), float(self.sound.nframes))
            start, stop = (was.stop if time == "start" else was.start), at
        if frequency is not None:
            at = min(max(y + dy, plot.top()), plot.bottom())
            at = self._frequency_at(at, self._lane)
            at = min(max(at, 0.0), self.sound.samplerate / 2)
            low, high = (was.high if frequency == "low" else was.low), at
        if start != stop and low != high:  # else it would be let go of
            self.select(start, stop, low, high)

    def _drag_selection(self, x: float, y: float) -> None:
        assert self._selecting is not None
        x0, y0, frame, frequency = self._selecting
        if not self._selecting_moved and abs(x - x0) < 3 and abs(y - y0) < 3:
            return
        self._selecting_moved = True
        plot = self._plot_rect(self._lane)
        x = min(max(x, plot.left()), plot.right())
        if self.selection_band is not None:
            self.select(frame, self.frame_at(x), *self.selection_band)
        elif frequency is None:
            self.select(frame, self.frame_at(x))
        else:
            high = self._frequency_at(y, self._lane)
            self.select(frame, self.frame_at(x), frequency, high)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.sound is None or self.stop <= self.start:
            return
        position = event.position()
        if self._reference_start is not None and self._reference_band is not None:
            start, stop = sorted(
                (self._reference_start, self._reference_frame(position.x()))
            )
            self.reference = Selection(start, stop, *self._reference_band)
            self.update()
            return
        if self._selecting is not None:
            self._drag_selection(position.x(), position.y())
        elif self._adjusting is not None:
            self._drag_side(position.x(), position.y())
        elif self._drag_band is not None:
            y, low, high = self._drag_band
            height = self._plot_rect(self._lane).height()
            shift = (position.y() - y) / height * (high - low)
            self.set_band(low + shift, high + shift)
        elif self._drag is None:
            self._point(position.x(), position.y())
        if self._drag is not None:
            x, start, stop = self._drag
            shift = (x - position.x()) / self._columns() * (stop - start)
            self.set_view(start + shift, stop + shift)
        self._point_line(position.x(), position.y())
        self.changed.emit()

    def _sample_at(self, x: float, y: float, lane: int) -> _Sample | str | None:
        """Nearest visible sample, a reason it is missing, or no sample inspection."""
        if self._detail is None:
            return None
        wave = self._wave_rect(lane)
        if not wave.contains(x, y):
            return None
        picture = self._pictures.get(self.channels[lane])
        if self._shown_version is None or picture is None or picture.samples is None:
            return "updating"
        frame = self.frame_at(x)
        if not self._detail.request.covered_at(frame):
            return "gap"
        first = math.ceil(self.start)
        samples = picture.samples
        index = min(max(math.floor(frame + 0.5) - first, 0), len(samples) - 1)
        if index < 0:
            return "no visible sample"
        if not np.isfinite(samples[index]):
            # Do not round the last covered sample into an adjacent gap.
            index = math.floor(frame) - first
            if not 0 <= index < len(samples) or not np.isfinite(samples[index]):
                return "no visible sample"
        value = float(samples[index])
        scale = self._sample_scale(wave, picture)
        point = QPointF(self._x_of(first + index), wave.center().y() - value * scale)
        return _Sample(first + index, value, point)

    @property
    def pointer(self) -> str:
        """Describe the current pointer, updating even when the view moves under it."""
        x, y = self._pointer_x, self._pointer_y
        if x is None or y is None or self.sound is None or self.stop <= self.start:
            return ""
        lane = self._lane_at(y)
        plot = self._plot_rect(lane)
        frame = min(max(self.frame_at(x), self.start), self.stop)
        step = (self.stop - self.start) / self.sound.samplerate / self._columns()
        suffix = ""
        sample = self._sample_at(x, y, lane)
        if isinstance(sample, _Sample):
            frame, value = sample.frame, sample.value
            suffix = f" · Frame: {frame} · Amplitude: {value:.9g} FS"
            metadata = self.sound.channels[self.channels[lane]]
            if metadata.scale and metadata.unit and metadata.unit.strip():
                suffix += f" · {value * metadata.scale:.9g} {metadata.unit.strip()}"
        elif sample == "gap":
            suffix = " · gap"
        elif isinstance(sample, str):
            return sample
        elif plot.top() <= y <= plot.bottom():
            suffix = f", {self._frequency_at(y, lane) / 1000:.2f} kHz"
        seconds = frame / self.sound.samplerate
        when = self.sound.start_datetime
        if when is not None:
            at = when + timedelta(seconds=seconds)
            time_text = f"{at:%Y-%m-%d} " + _clock(
                (self._origin() + seconds) % 86400, step
            )
        elif isinstance(sample, _Sample):
            time_text = f"{seconds:.6f} s"
        else:
            time_text = _clock(seconds, step)
        prefix = "Sample: " if isinstance(sample, _Sample) else "Pointer: "
        return prefix + time_text + suffix

    def _invalidate_pointer(self) -> None:
        """Repaint the thin strips occupied by the cursor and any level label."""
        x, y = self._pointer_x, self._pointer_y
        if x is None or y is None or self.sound is None or self.stop <= self.start:
            return
        if self.settings.guides or len(self.channels) > 1:
            self.update(int(x) - 2, 0, 5, self.height())
        sample = self._sample_at(x, y, self._lane_at(y))
        if isinstance(sample, _Sample):
            self.update(round(sample.point.x()) - 6, 0, 13, self.height())
        for guide in self._guides():
            self.update(0, int(guide.y) - 2, self.width(), 5)
            self.update(guide.box.toAlignedRect().adjusted(-2, -2, 2, 2))

    def _point_line(self, x: float | None, y: float | None = None) -> None:
        """Invalidate both the old and new positions, including any snapped dot."""
        self._invalidate_pointer()
        self._pointer_x, self._pointer_y = x, y
        self._invalidate_pointer()

    def event(self, event: QEvent) -> bool:
        # Pointing at an annotation says what it is.
        if event.type() == QEvent.Type.ToolTip and isinstance(event, QHelpEvent):
            index = self.annotation_at(event.pos().x(), event.pos().y())
            text = "" if index is None else self.describe_annotation(index)
            if text:
                QToolTip.showText(event.globalPos(), text, self)
            else:
                QToolTip.hideText()
                event.ignore()
            return True
        return super().event(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._point_line(None)
        self.changed.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        control = event.modifiers() & Qt.KeyboardModifier.ControlModifier
        shift = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if control and key == Qt.Key.Key_Up:
            self.zoom_band(0.5)
        elif control and key == Qt.Key.Key_Down:
            self.zoom_band(2.0)
        elif key == Qt.Key.Key_PageUp:
            self.pan_band(0.2)
        elif key == Qt.Key.Key_PageDown:
            self.pan_band(-0.2)
        elif key == Qt.Key.Key_Left:
            self.pan(-0.2)
        elif key == Qt.Key.Key_Right:
            self.pan(0.2)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom(0.5)
        elif key in (Qt.Key.Key_Down, Qt.Key.Key_Minus):
            self.zoom(2.0)
        elif key == Qt.Key.Key_Home:
            self.show_all()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.zoom_to_selection(band=bool(shift))
        elif key == Qt.Key.Key_Escape:
            self.clear_selection()
        else:
            super().keyPressEvent(event)
