"""Selection measurements and their background reader."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from sound import Sound, format_duration

from ._measure import measure, measuring_scan
from ._readers import Source, _Worker
from ._render import _calibration
from ._scan import Scan
from ._view import SpectrogramView, _clock


class SelectionInfo(QLabel):
    """Two lines on what is selected in a view: where it is, and measurements.

    The measurements are read from the file by a thread of this widget, from
    a Sound of its own, so that they wait for nothing and nothing for them.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # As for the status line: its text must not ask for room.
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.setToolTip(
            "Levels are in decibels relative to a sine as large as the "
            "recording can hold.\nThe level is that of the selected "
            "frequencies; the largest sample is of all frequencies.\n"
            "For a channel whose sidecar gives it a scale and a unit, they "
            "are of what was measured:\nthe level relative to what is "
            "written after it, the largest sample in the unit."
        )
        self.hide()
        self._key: tuple | None = None
        self._source: Source | None = None
        self._sound: Sound | None = None
        self._worker: _Worker | None = None
        self._scan: Scan | None = None
        self._where = ""
        self._delay = QTimer(self)  # not for every pixel of a drag
        self._delay.setSingleShot(True)
        self._delay.setInterval(150)
        self._delay.timeout.connect(self._start)
        self._poll = QTimer(self)
        self._poll.setInterval(40)
        self._poll.timeout.connect(self._look)

    def show_for(self, source: Source | None, view: SpectrogramView) -> None:
        """Describe what is selected in ``view``, which shows ``source``."""
        sound, selection, settings = view.sound, view.selection, view.settings
        key = None
        if source and sound and selection and settings.selection_info:
            key = (source, selection, view.channels, settings.nfft, settings.padding)
        if key == self._key:
            return
        self._key = key
        self._scan = None
        self._poll.stop()
        if key is None or sound is None or selection is None:
            self._delay.stop()
            self.hide()
            return
        rate = sound.samplerate
        origin = view._origin()
        clock = sound.start_datetime is not None
        begin, end = (
            _clock((origin + frame / rate) % 86400 if clock else frame / rate, 0.001)
            for frame in (selection.start, selection.stop)
        )
        length = (selection.stop - selection.start) / rate
        self._where = (
            f"Selected {begin} – {end} · {format_duration(length)} · "
            f"frames {round(selection.start)}–{round(selection.stop)}"
        )
        if selection.low > 0 or selection.high < rate / 2:
            self._where += (
                f" · {selection.low / 1000:.2f} – {selection.high / 1000:.2f} kHz"
            )
        self.setText(f"{self._where}\nMeasuring…")
        self.show()
        self._delay.start()

    def _start(self) -> None:
        if self._key is None:
            return
        source, selection, channels, nfft, padding = self._key
        try:
            if self._sound is None or self._source is not source:
                self.close_sound(keep=True)
                self._sound, self._source = source.open(), source
            self._scan = measuring_scan(
                self._sound,
                selection.start,
                selection.stop,
                channels=channels,
                nfft=nfft,
                padding=padding,
            )
        except Exception as e:  # anything a broken file can throw
            self.setText(f"{self._where}\n⚠ {e}")
            return
        if self._worker is None:
            self._worker = _Worker()
        self._worker.submit(self._scan)
        self._poll.start()

    def _look(self) -> None:
        scan, worker = self._scan, self._worker
        if scan is None or worker is None or self._key is None:
            self._poll.stop()
        elif worker.error:
            self._poll.stop()
            self.setText(f"{self._where}\n⚠ {worker.error}")
        elif scan.done:
            self._poll.stop()
            selection = self._key[1]
            lines = []
            for channel, snap in zip(scan.channels, scan.snapshots(), strict=True):
                found = measure(scan, snap, selection.low, selection.high)
                if found is None:
                    lines = ["Nothing was recorded here."]
                    break
                calibration = _calibration(scan.sound, channel)
                if calibration is None:
                    level = f"{found.band_level:.1f} dB"
                    largest = f"{found.peak_level:.1f} dB"
                else:
                    level = (
                        f"{found.band_level + calibration.offset:.1f} dB "
                        f"re {calibration.reference}"
                    )
                    largest = calibration.amount(10 ** (found.peak_level / 20))
                text = (
                    f"Peak frequency {found.peak_frequency / 1000:.2f} kHz · "
                    f"level {level} · largest sample {largest}"
                )
                if found.share < 1:
                    text += f" · estimated from {100 * found.share:.2g} % of it"
                if len(scan.channels) > 1:  # a line for each, by its name
                    text = f"{scan.sound.channel_names[channel]}: {text}"
                lines.append(text)
            self.setText("\n".join([self._where, *lines]))

    def finish(self, timeout: float = 30.0) -> bool:
        """Wait for the measurements; returns whether they are there."""
        if self._delay.isActive():
            self._delay.stop()
            self._start()
        deadline = time.monotonic() + timeout
        while self._poll.isActive() and time.monotonic() < deadline:
            self._look()
            time.sleep(0.002)
        return self._key is not None and not self._poll.isActive()

    def close_sound(self, keep: bool = False) -> None:
        """Let go of the file; with ``keep`` what is described stays."""
        if self._worker is not None:
            self._worker.stop()  # ends the reading first
            self._worker = None
        if self._sound is not None and self._source is not None:
            self._source.close(self._sound)
        self._sound = self._source = None
        if not keep:
            self._key = self._scan = None
            self._delay.stop()
            self._poll.stop()
            self.hide()
