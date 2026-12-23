"""Temporary song workspace in a Sound Explorer browser."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from sound import Annotation, AnnotationFile, Sound
from soundexplorer.browser import Selection

from . import _corrections, _review
from ._boundaries import Box, _manual_box, boundary_info
from ._snapsettings import SnapSettings

if TYPE_CHECKING:
    from .tools import LabTools


class SongReview(QObject):
    """Keep the active parent independent of the selected child and its label."""

    def __init__(self, tools: LabTools):
        super().__init__(tools)
        self.tools = tools
        self.panel = panel = tools.panel
        self.editor = tools.annotator
        self.song_id = ""
        self.source: Sound | None = None
        self.variant: str | None = None
        self.settings = tools.settings
        self.parts: list[Annotation] = []
        self.document: AnnotationFile | None = None
        self.background = ""
        self.notice = ""
        self.manual = False
        self.manual_action = QAction("Manual syllable review", self)
        self.manual_action.setCheckable(True)
        self.manual_action.setToolTip(
            "Review songs without detector suggestions or snapping. Choose before opening a song."
        )
        self.action = QAction("Review song…", self)
        self.action.triggered.connect(self.start)
        panel.annotation_menu.connect(self._menu)
        panel.annotation_editable = self.can_edit
        self.bar = QWidget()
        layout = QVBoxLayout(self.bar)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(3)
        self.summary = QLabel()
        self.details = QLabel()
        for label in (self.summary, self.details):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            layout.addWidget(label)
        top, bottom = QHBoxLayout(), QHBoxLayout()
        layout.addLayout(top)
        layout.addLayout(bottom)

        def button(row, text, slot):
            b = QPushButton(text)
            b.clicked.connect(slot)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            row.addWidget(b)
            return b

        self.previous = button(top, "Previous song", lambda: self.step(-1))
        self.next = button(top, "Next song", lambda: self.step(1))
        self.channel = QComboBox()
        self.channel.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.channel.setMinimumContentsLength(16)
        self.channel.currentIndexChanged.connect(self._channel_changed)
        top.addWidget(self.channel)
        self.play = button(top, "Play song", self._play)
        self.play_selection = button(top, "Play selection", panel.toggle_play)
        panel.view.changed.connect(self._selection_changed)
        button(top, "Close", self.close)
        self.preview_button = button(bottom, "Preview", self.preview)
        self.apply_button = button(bottom, "Apply", self.apply)
        self.discard_button = button(bottom, "Discard", self.discard)
        self.mark = button(bottom, "Mark reviewed", lambda: self.decide("reviewed"))
        self.exclude = button(bottom, "Exclude…", self._exclude)
        self.reopen = button(bottom, "Reopen", lambda: self.decide("reopen"))
        panel.add_below_view(self.bar)
        self.bar.hide()
        self.defaults = QPushButton("Use as recording defaults")
        self.defaults.clicked.connect(self._save_defaults)
        form_layout = tools.form.layout()
        assert form_layout is not None
        form_layout.addWidget(self.defaults)
        self.defaults.hide()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(60)
        self.timer.timeout.connect(self.preview)
        panel.annotations_changed.connect(self._changed)
        panel.annotation_settings_changed.connect(self._changed)
        self.action.setEnabled(bool(_review.songs(panel.annotations)))

    @property
    def fixed_margin(self) -> bool:
        song = self.song
        if song is None:
            return False
        info = boundary_info(song)
        return _review.reference(song) is not None or bool(
            info and (info.rough is not None or info.previous is not None)
        )

    def _selection_changed(self) -> None:
        if self.song_id:
            self.play_selection.setEnabled(self.panel.view.selection is not None)

    def can_edit(self, item: Annotation) -> bool:
        """Protect an exclusion even in free annotation and the browser menu."""
        sound = self.panel.sound
        if sound is None:
            return False
        if self.song_id and (item.parent != self.song_id or item.level != "syllable"):
            return False
        song = (
            item
            if item.level == "song"
            else next(
                (
                    a
                    for a in self.panel.annotations
                    if a.id == item.parent and a.level == "song"
                ),
                None,
            )
        )
        return (
            song is None
            or song.stop is None
            or _review.assess(song, self.panel.annotations, sound.samplerate).state
            != "Excluded"
        )

    @property
    def editable(self) -> bool:
        song, sound = self.song, self.panel.sound
        return bool(
            song
            and sound
            and (self.channel_index is not None or sound.nchannels == 1)
            and _review.assess(song, self.panel.annotations, sound.samplerate).state
            != "Excluded"
        )

    def _menu(self, menu: QMenu, index: int) -> None:
        a = self.panel.annotations[index]
        if a.level == "song" and a.stop is not None:
            label = (
                "Review song manually"
                if self.manual_action.isChecked()
                else "Review song"
            )
            menu.addAction(label, lambda: self.open(a.id))
        elif self._correctable(a):
            frame = menu.property("frame")
            document = self.panel.annotation_document

            def edit(direction: int) -> None:
                if document is not self.panel.annotation_document:
                    self.editor._say("Annotations changed. Choose the syllable again.")
                    return
                self.correct(a, direction, frame)

            if frame is not None:
                menu.addAction("Split here\tCtrl+K", partial(edit, 0)).setEnabled(
                    a.stop is not None and a.start < frame < a.stop
                )
            song = self.song
            assert song is not None
            siblings = _review.children(song, self.panel.annotations)
            i = siblings.index(a)
            for direction, label in (
                (-1, "Merge with previous\tCtrl+["),
                (1, "Merge with next\tCtrl+]"),
            ):
                neighbour = i + direction
                menu.addAction(label, partial(edit, direction)).setEnabled(
                    0 <= neighbour < len(siblings)
                    and siblings[neighbour].channel == a.channel
                )

            menu.addSeparator()
            menu.addAction("Adjust band…", partial(self.adjust_band, a))
            menu.addAction(
                "Use song band", partial(self.set_band, a, song.low, song.high)
            ).setEnabled((a.low, a.high) != (song.low, song.high))
            if not self.manual:
                menu.addAction(
                    "Recalculate boundaries\tShift+Enter", partial(self.recalculate, a)
                )

    def recalculate(self, a: Annotation) -> bool:
        if self.manual or not self._correctable(a) or a not in self.panel.annotations:
            return False
        self.editor.choose(self.panel.annotations.index(a))
        return self.editor.reopen()

    def adjust_band(self, a: Annotation) -> None:
        """Edit just the two frequency limits, in Hz, without rerunning detection."""
        sound = self.panel.sound
        if not sound or not self._correctable(a):
            return
        document = self.panel.annotation_document
        rate = sound.samplerate
        dialog = QDialog(self.panel)
        dialog.setWindowTitle("Adjust syllable band")
        form = QFormLayout(dialog)

        def frequency(label: str, value: float) -> QDoubleSpinBox:
            spin = QDoubleSpinBox()
            spin.setDecimals(3)
            spin.setRange(0, rate / 2)
            spin.setSuffix(" Hz")
            spin.setValue(value * rate)
            form.addRow(label, spin)
            return spin

        low = frequency("Lower limit", a.low or 0.0)
        high = frequency("Upper limit", a.high or 0.5)
        original = (low.value(), high.value())
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)

        def validate() -> None:
            buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(
                low.value() < high.value()
            )

        low.valueChanged.connect(validate)
        high.valueChanged.connect(validate)
        validate()
        if (
            dialog.exec() == QDialog.DialogCode.Accepted
            and document is self.panel.annotation_document
        ):
            lo = (a.low or 0.0) if low.value() == original[0] else low.value() / rate
            hi = (a.high or 0.5) if high.value() == original[1] else high.value() / rate
            if (lo, hi) == (0.0, 0.5):
                self.set_band(a, None, None)
            else:
                self.set_band(a, lo, hi)
        dialog.deleteLater()

    def set_band(self, a: Annotation, low: float | None, high: float | None) -> bool:
        """Save a manual frequency correction with the original frame bounds."""
        if not self._correctable(a) or a not in self.panel.annotations:
            return False
        if (a.low, a.high) == (low, high):
            return False
        moved = _manual_box(a, replace(Box.of(a), low=low, high=high))
        items = [moved if item.id == a.id else item for item in self.panel.annotations]
        if not self.editor._store(items):
            return False
        self.editor._choose_id(a.id, select=True)
        return True

    def _correctable(self, a: Annotation) -> bool:
        return bool(
            self.song
            and self.editable
            and not self.editor.pending
            and not self.editor.edit_reference
            and a.level == "syllable"
            and a.stop is not None
            and a.parent == self.song_id
        )

    def split_at_pointer(self) -> None:
        view = self.panel.view
        pos = view.mapFromGlobal(QCursor.pos())
        index = view.annotation_at(pos.x(), pos.y())
        if index is None:
            self.editor._say("Point inside a saved syllable to split it")
            return
        self.correct(self.panel.annotations[index], 0, round(view.frame_at(pos.x())))

    def merge_selected(self, direction: int) -> None:
        if self.editor.chosen is None:
            self.editor._say("Select a saved syllable to merge")
            return
        self.correct(self.panel.annotations[self.editor.chosen], direction)

    def correct(self, a: Annotation, direction: int, frame: int | None = None) -> bool:
        """Correct a saved child, independently of any comparison preview."""
        song = self.song
        if song is None or a not in self.panel.annotations or not self._correctable(a):
            self.editor._say("Choose a saved syllable of the active, editable song")
            return False
        try:
            if direction:
                change = _corrections.merge(
                    song, self.panel.annotations, a, direction, self.editor.annotator
                )
            elif frame is not None:
                change = _corrections.split_at(a, frame, self.editor.annotator)
            else:
                raise ValueError("Choose a split position")
        except ValueError as error:
            self.editor._say(str(error))
            return False
        return self.commit_correction(change)

    def commit_correction(self, change: _corrections.Correction) -> bool:
        panel, editor = self.panel, self.editor
        document = panel.annotation_document
        active = self.song_id
        if not all(self.can_edit(a) and a in panel.annotations for a in change.sources):
            editor._say("Cannot edit these syllables")
            return False
        try:
            items = change.apply(panel.annotations)
        except ValueError as error:
            editor._say(str(error))
            return False
        merging = len(change.sources) == 2
        if change.needs_confirmation:
            action = (
                "Merge these syllables"
                if merging
                else f"Split into {len(change.results)} syllables"
            )
            label = (
                "The shared label will be kept."
                if change.results[0].label
                else "The new syllables will be unlabelled."
            )
            answer = QMessageBox.question(
                panel,
                "Correct segmentation",
                f"{action}?\n\n{label} Source labels, flags, notes, metadata and original estimates "
                "will be saved in the history. Flags and notes will not be applied to the new syllables.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return False
        if (
            active != self.song_id
            or document is not panel.annotation_document
            or not all(self.can_edit(a) for a in change.sources)
        ):
            editor._say("Annotations changed. Choose the syllable again.")
            return False
        if not editor._store(items):
            return False
        editor.cancel()
        editor._choose_id(change.results[-1].id, select=True)
        editor._say(
            "Merged syllables" if merging else f"Split into {len(change.results)}"
        )
        return True

    @property
    def song(self) -> Annotation | None:
        if (
            not self.song_id
            or self.source is not self.panel.sound
            or self.variant != self.panel.variant
        ):
            return None
        return next(
            (a for a in _review.songs(self.panel.annotations) if a.id == self.song_id),
            None,
        )

    @property
    def channel_index(self) -> int | None:
        return self.channel.currentData()

    def start(self) -> None:
        songs = _review.songs(self.panel.annotations)
        if not songs:
            return
        chosen = self.editor.chosen
        if chosen is not None:
            a = self.panel.annotations[chosen]
            for s in songs:
                if s.id in (a.id, a.parent):
                    self.open(s.id)
                    return
        if len(songs) == 1:
            self.open(songs[0].id)
            return
        sound = self.panel.sound
        assert sound is not None
        labels = [
            f"{i + 1}   {s.start / sound.samplerate:.3f} s   {s.label}   ·   {_review.assess(s, self.panel.annotations, sound.samplerate).state}"
            for i, s in enumerate(songs)
        ]
        label, ok = QInputDialog.getItem(
            self.panel, "Review song", "Song", labels, 0, False
        )
        if ok:
            self.open(songs[labels.index(label)].id)

    def open(self, song_id: str) -> None:
        panel, view = self.panel, self.panel.view
        sound = panel.sound
        song = next(
            (a for a in _review.songs(panel.annotations) if a.id == song_id), None
        )
        if sound is None or song is None or song.stop is None:
            return
        if not self.song_id:
            # Freeze the mode across navigation. Switching requires closing
            # review so that a manual session cannot reveal a proposal by accident.
            self.manual = self.manual_action.isChecked()
            self.manual_action.setEnabled(False)
            self.original = (
                view.start,
                view.stop,
                view.low,
                view.high,
                view.channels,
                view.channel,
                self.editor.active,
                panel.settings_action.isChecked(),
            )
        self.source, self.variant, self.song_id = sound, panel.variant, song.id
        self._clear()
        self.panel.player.stop()
        self.editor.noise_return = None
        self.editor.set_active(True)
        self.editor.cancel()
        self.editor.set_level("syllable")
        self._selection_changed()
        panel.channel.setEnabled(False)
        self.editor.strip_area.hide()
        self.editor.preview = []
        self.editor._preview_key = None
        view.annotation_focus = song.id
        margin = max((song.stop - song.start) * 0.1, sound.samplerate * 0.025)
        view.set_view(song.start - margin, song.stop + margin)
        rate = sound.samplerate
        lo, hi = (song.low or 0) * rate, (song.high or 0.5) * rate
        pad = 0.1 * (hi - lo)
        view.set_band(max(0, lo - pad), min(rate / 2, hi + pad))
        with QSignalBlocker(self.channel):
            self.channel.clear()
            names = sound.channel_names
            if song.channel is None and sound.nchannels > 1:
                self.channel.addItem("Select channel…", None)
                for c in range(sound.nchannels):
                    self.channel.addItem(f"Channel {c + 1} ({names[c]})", c)
            else:
                c = song.channel or 0
                self.channel.addItem(f"Channel {c + 1} ({names[c]})", song.channel)
        self.bar.show()
        self._form_mode(True)
        if not self.manual:
            panel.settings_action.setChecked(True)
            if self.tools.section is not None:
                self.tools.section.setExpanded(True)
            # Allow the layout to settle after expanding the section.
            QTimer.singleShot(0, self, self._reveal_settings)
        self.settings = self.tools.settings
        self._channel_changed()
        view.setFocus()

    def _reveal_settings(self) -> None:
        if (
            self.song_id
            and not self.manual
            and isinstance(self.panel.settings_panel, QScrollArea)
        ):
            self.panel.settings_panel.ensureWidgetVisible(self.tools.form)

    def _form_mode(self, active: bool) -> None:
        form = self.tools.form
        for w in (form.only_box, form.use_defaults, form.make_default):
            w.setVisible(not active)
        self.defaults.setVisible(active and not self.manual)
        section = self.tools.section
        if section is not None:
            section.setVisible(not self.manual)
        form.setVisible(not self.manual and (section is None or section.isExpanded()))
        for button in (self.preview_button, self.apply_button, self.discard_button):
            button.setVisible(not self.manual)

    def close(self) -> None:
        if not self.song_id:
            return
        panel, view = self.panel, self.panel.view
        start, stop, low, high, channels, channel, active, shown = self.original
        restore = self.source is panel.sound
        self.panel.player.stop()
        self.source, self.song_id = None, ""
        self.manual = False
        self.manual_action.setEnabled(True)
        self._clear()
        panel.channel.setEnabled(True)
        view.annotation_focus = None
        view.selection_band = None
        view.update()
        self.bar.hide()
        self._form_mode(False)
        self.editor.cancel()
        self.editor.noise_return = None
        self.editor.set_level("song")
        self.editor.message = ""
        self.editor.set_active(active)
        self.editor.strip_area.setVisible(active)
        panel.settings_action.setChecked(shown)
        if restore:
            panel.show_channels(channels)
            view.listen(channel)
            view.set_view(start, stop)
            view.set_band(low, high)
        self.tools._show()

    def step(self, direction: int) -> None:
        songs = _review.songs(self.panel.annotations)
        song = self.song
        if song is not None:
            i = songs.index(song) + direction
            if 0 <= i < len(songs):
                self.open(songs[i].id)

    def _play(self) -> None:
        song = self.song
        if song is None:
            return
        self.editor.cancel()
        self.panel.player.stop()
        self.panel.select_annotation(self.panel.annotations.index(song))
        self.panel.toggle_play()

    def _channel_changed(self) -> None:
        song = self.song
        if song is None:
            return
        self.editor.cancel()
        self.panel.player.stop()
        c = self.channel_index
        if c is not None:
            self.panel.show_channels([c])
            self.panel.view.listen(c)
        self.preview()

    def _changed(self) -> None:
        self.action.setEnabled(bool(_review.songs(self.panel.annotations)))
        if not self.song_id:
            return
        if self.song is None:
            self.close()
            return
        self._clear()
        if self.editor.pending is not None:
            self.editor.cancel()
        self._show()

    def _clear(self) -> None:
        self.timer.stop()
        self.document = None
        self.parts = []
        self.notice = self.background = ""
        self.panel.view.set_preview([], None)

    def begin_correction(self) -> None:
        """Dismiss comparisons without resetting the local detector settings."""
        self._clear()
        self._show()

    def suspend_preview(self) -> None:
        """Hide proposals during temporary noise marking, retaining local settings."""
        self._clear()
        self.notice = (
            "Shift-drag a quiet interval. Enter saves the reference, Esc cancels."
        )
        self._show()

    def discard(self) -> None:
        self._clear()
        self.settings = self.tools.settings
        self._show()

    def edit(self, settings: SnapSettings) -> None:
        if self.manual:
            return
        self._clear()
        self.settings = settings
        self._show()
        self.timer.start()

    def _save_defaults(self) -> None:
        if (
            not self.manual
            and self.song is not None
            and self.tools.set_own(self.settings)
        ):
            self.preview()

    def escape(self) -> None:
        if self.document is not None or self.timer.isActive() or self.notice:
            self.discard()
        elif self.panel.view.selection is not None or self.editor.chosen is not None:
            self.editor.cancel()
        else:
            self.close()

    def preview(self) -> None:
        self._clear()
        if (
            self.manual
            or self.editor.pending is not None
            or self.editor.level == "noise"
            or self.editor.edit_reference
        ):
            self._show()
            return
        song = self.song
        panel = self.panel
        if song is None:
            return
        try:
            sound = self.editor._own_sound()
            if sound is None:
                raise ValueError("Recording unavailable")
            self.parts, self.background = _review.propose(
                sound,
                song,
                panel.annotations,
                self.channel_index,
                self.settings,
                self.editor.annotator,
            )
            rate = sound.samplerate
            panel.view.set_preview(
                [
                    Selection(
                        p.start, p.stop, (p.low or 0) * rate, (p.high or 0.5) * rate
                    )
                    for p in self.parts
                    if p.stop is not None
                ],
                self.channel_index,
            )
            self.document = panel.annotation_document
            opened = []
            for part in self.parts:
                info = boundary_info(part)
                if info and info.open_start:
                    opened.append("start")
                if info and info.open_stop:
                    opened.append("end")
            if opened:
                self.notice = "Open edges at " + " and ".join(opened)
            if not self.parts:
                self.notice = "No events found. Adjust settings or draw a syllable."
        except Exception as error:  # file readers may raise backend-specific errors
            self._clear()
            self.notice = str(error) or "The song could not be read"
        self._show()

    def apply(self) -> bool:
        song = self.song
        sound = self.panel.sound
        if (
            self.manual
            or song is None
            or sound is None
            or self.document is not self.panel.annotation_document
        ):
            return False
        try:
            items = _review.apply_proposal(
                song, self.panel.annotations, self.parts, sound.samplerate
            )
        except ValueError as error:
            self.notice = str(error)
            self._show()
            return False
        return self.panel.store_annotations(items)

    def _exclude(self) -> None:
        reason, ok = QInputDialog.getText(
            self.panel, "Exclude from segmentation", "Reason"
        )
        if ok:
            self.decide("excluded", reason)

    def decide(self, action: str, reason: str = "") -> bool:
        song = self.song
        sound = self.panel.sound
        if song is None or sound is None:
            return False
        try:
            items = _review.decide(
                song,
                self.panel.annotations,
                sound.samplerate,
                action,
                self.editor.annotator,
                reason,
            )
        except ValueError as error:
            self.notice = str(error)
            self._show()
            return False
        return self.panel.store_annotations(items)

    def _show(self) -> None:
        song = self.song
        sound = self.panel.sound
        if song is None or sound is None:
            return
        items = self.panel.annotations
        songs = _review.songs(items)
        i = songs.index(song)
        rate = sound.samplerate
        self.panel.view.selection_band = (
            (song.low or 0.0) * rate,
            (song.high or 0.5) * rate,
        )
        status = _review.assess(song, items, rate)
        excluded = status.state == "Excluded"
        ready = self.channel_index is not None or sound.nchannels == 1
        self.previous.setEnabled(i > 0)
        self.next.setEnabled(i + 1 < len(songs))
        self.play.setEnabled(ready)
        self.channel.setEnabled(self.channel.count() > 1)
        self.apply_button.setEnabled(
            bool(self.parts and not status.count and not excluded and ready)
        )
        self.mark.setEnabled(status.can_review and status.state != "Reviewed")
        self.reopen.setVisible(status.state in ("Reviewed", "Excluded", "Needs review"))
        self.exclude.setEnabled(not excluded)
        who = self.editor.annotator or "No annotator set"
        name = self.panel.annotations_file
        text = f"{name.name if name else self.panel.title}  ·  {who}  ·  Song {i + 1} of {len(songs)}  ·  {status.state}  ·  {status.count} saved"
        if self.manual:
            text = "Manual review  ·  " + text
        elif self.document is not None:
            text += f"  ·  {len(self.parts)} proposed"
        self.summary.setText(text)
        messages = [
            f"{(song.low or 0) * rate:g}–{(song.high or 0.5) * rate:g} Hz",
            *status.conflicts,
            *status.warnings,
            status.reason,
            self.notice,
        ]
        if status.state == "Needs review":
            previous = _review.decision(song)
            if previous:
                messages.append(f"Previous decision: {previous['decision']}")
        if excluded:
            messages.append("Reopen to edit")
        elif status.count and self.document is not None:
            messages.append("Comparison only. Edit saved syllables or discard preview.")
        elif ready and not self.editor.edit_reference and not self.notice:
            messages.append(
                "Shift-drag to draw a syllable · Enter to save"
                if self.manual
                else "Shift-drag to snap · Ctrl+Shift-drag to insert manually"
            )
        self.details.setText(" · ".join(m for m in messages if m))
        self.editor.sync_reference()
        self.tools._show()
