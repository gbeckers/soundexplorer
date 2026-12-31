"""Browser controls, document editing and the lifetime of a displayed recording."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPoint, QSettings, QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence, QMouseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from sound import (
    Annotation,
    AnnotationFile,
    Sound,
    annotations_path,
    file_samplerate,
    format_duration,
    raven_selections_path,
    read_annotation_file,
    write_raven_selections,
)

from . import _annotation_ui, _olympus
from ._exports import choose_export
from ._navigation import Selection, playback_page
from ._player import Feed, Player
from ._readers import Source, _Saver
from ._reference import ReferenceSound
from ._render import _COLORMAPS, ViewSettings, _calibration
from ._selection_info import SelectionInfo
from ._view import SpectrogramView, _clock
from .overview import OverviewProvider
from .sections import SettingsSection


class _TickMenu(QMenu):
    """A menu that stays open while things in it are ticked."""

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        action = self.activeAction()
        if action is not None and action.isCheckable() and action.isEnabled():
            action.trigger()
        else:
            super().mouseReleaseEvent(event)


_DEFAULT_WINDOW_MS = 10.0
_WINDOW_PRESETS_MS = (
    0.5,
    0.75,
    1,
    1.5,
    2,
    3,
    4,
    6,
    8,
    10,
    12,
    16,
    24,
    32,
    48,
    64,
    96,
    128,
)
# The display buffers grow with bins × columns × channels, before colouring.
_MAX_WINDOW_FRAMES = 8192


class BrowserPanel(QStackedWidget):
    """One recording to look at, with what to do with it in a bar above it.

    A widget for any window: it shows either the recording or a message.
    :attr:`changed` is emitted whenever it shows something else, and
    :attr:`saved` with its path when a file has been written. The settings
    of the picture are in a panel on the right that :attr:`settings_action`
    shows and hides; :meth:`restore` makes them last between sessions.

    Use :meth:`open` for a path or :meth:`show_sound` to borrow a Sound.
    Call :meth:`release` before the host window is destroyed.
    With ``external_annotations=True``, the host supplies read-only annotations
    through :meth:`set_external_annotations` and handles :attr:`annotation_activated`.

    For tools
    ---------
    A program that adds to the panel, as ``soundlab`` adds its annotation
    mode, uses these and nothing whose name starts with ``_``:

    - what is shown: :attr:`sound`, :attr:`source` (see :class:`Source`),
      :attr:`view` (the :class:`SpectrogramView`, with what it draws and
      says), :meth:`show_channels`, and the signal :attr:`changed`;
    - the annotations: :attr:`annotations`, :attr:`annotations_file`,
      :attr:`annotations_error`, :meth:`store_annotations`,
      :meth:`remove_annotation`, :meth:`select_annotation`, :meth:`undo`,
      :meth:`redo`, and the signal :attr:`annotations_changed`;
    - tool data in :attr:`annotation_document`, updated with
      :meth:`set_annotation_extension`, and the signal
      :attr:`annotation_settings_changed`;
    - room in the panel: :meth:`add_below_view`, :meth:`add_settings`,
      :meth:`add_status` and :meth:`refresh_status`;
    - what lasts between sessions: :attr:`store`, and the signals
      :attr:`restored` and :attr:`settings_changed`.
    """

    changed = Signal()
    saved = Signal(Path)
    #: Tools may add actions to the context menu of an annotation.
    #: Its "frame" property holds the nearest frame at the click.
    annotation_menu = Signal(object, int)
    #: In external mode, the stable ID of the annotation clicked in the view.
    annotation_activated = Signal(str)
    #: Emitted when the annotations are other ones: read, written or undone.
    annotations_changed = Signal()
    #: Emitted on opening a document or changing any document extension.
    annotation_settings_changed = Signal()
    #: Emitted when the settings of the picture have been changed.
    settings_changed = Signal()
    #: Emitted when :meth:`restore` has taken what a store keeps.
    restored = Signal()

    def __init__(
        self,
        hint: str = "",
        parent: QWidget | None = None,
        *,
        external_annotations: bool = False,
        overview_provider: OverviewProvider | None = None,
    ) -> None:
        super().__init__(parent)
        self._external_annotations = external_annotations
        self.path: Path | None = None  # of a file; not of a Sound that was given
        self._hint = hint
        self.source: Source | None = None
        self.sound: Sound | None = None
        self.title = ""
        self._store: QSettings | None = None

        self._host_overview = overview_provider is not None
        self.view = SpectrogramView(overview_provider=overview_provider)
        if external_annotations:
            self.view.clicked.connect(self._activate_annotation)
        self.info = SelectionInfo()
        self.status = QLabel()
        self.channel = QPushButton()
        self.channel.setMenu(_TickMenu(self.channel))
        self.channel.setToolTip(
            "The channels that are shown, one below the other.\n"
            "Of several, the one last clicked in is the one that is played;\n"
            "with Stereo in the settings, it and the one below it are."
        )
        self._channel_actions: list[QAction] = []
        self.view.listened.connect(self._listen)

        self.player = Player(self)
        self._play_sound: Sound | None = None  # the player reads one of its own
        self._play_band: tuple[float, float] | None = None
        self.play_action = QAction(self)
        self.play_action.setShortcut(QKeySequence(Qt.Key.Key_Space))
        self.play_action.triggered.connect(self.toggle_play)
        self.stop_action = QAction("Stop", self)
        self.stop_action.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_MediaStop)
        )
        self.stop_action.setToolTip("Stop playing")
        self.stop_action.triggered.connect(self.player.stop)
        transport = []
        for act in (self.play_action, self.stop_action):
            # Only with the keyboard in this panel: Space means much elsewhere.
            act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            self.addAction(act)
            button = QToolButton()
            button.setDefaultAction(act)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            transport.append(button)
        self.player.moved.connect(self._follow_player)
        self.player.changed.connect(self._sync_player)

        self.save_action = QAction("&Save selection as…", self)
        self.save_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.save_action.setToolTip(
            "Write the selected time, of all channels and all frequencies, "
            "to a new WAVE file"
        )
        self.save_action.triggered.connect(self.choose_save)
        self.save_action.setEnabled(False)
        self.save_reference_action = QAction("Save reference sound as…", self)
        self.save_reference_action.setEnabled(False)
        self.save_reference_action.triggered.connect(self._save_reference)
        self._saver: _Saver | None = None
        self._saving: QProgressDialog | None = None
        self._saved = ""  # what the status line says of the last file written
        self._saved_selection: Selection | None = None
        self._save_poll = QTimer(self)
        self._save_poll.setInterval(50)
        self._save_poll.timeout.connect(self._look_at_saving)

        #: The file that the annotations of the recording are kept in, if it
        #: is a recording that has a file; and what they are.
        self.annotations_file: Path | None = None
        self.annotations: list[Annotation] = []
        self._annotation_document = AnnotationFile()
        self._annotation_notice = ""
        #: Why the annotations file is not used, or ``""``. It is not written
        #: then: it is someone's work.
        self.annotations_error = ""
        # What tools add to the status line: see :meth:`add_status`.
        self._status_notes: list[Callable[[], str]] = []
        #: Kept apart from the others: annotations are then read from and
        #: written to ``<filename>.<variant>.annot.json``. See
        #: :func:`sound.annotations_path`; set it before a recording is opened.
        self.variant: str | None = None
        #: Optional tool policy for the browser's individual edit and remove actions.
        self.annotation_editable: Callable[[Annotation], bool] | None = None
        # What the annotations were before each change, and after each undo.
        self._undone: list[list[Annotation]] = []
        self._redone: list[list[Annotation]] = []
        self.undo_action = QAction("&Undo", self)
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.undo_action.triggered.connect(self.undo)
        self.redo_action = QAction("&Redo", self)
        self.redo_action.setShortcut(QKeySequence("Ctrl+Shift+Z"))
        self.redo_action.triggered.connect(self.redo)
        for act in (self.undo_action, self.redo_action):
            act.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            act.setEnabled(False)
            self.addAction(act)
        self.annotate_action = QAction("&Annotate selection…", self)
        self.annotate_action.setShortcut(QKeySequence("Ctrl+L"))
        self.annotate_action.setToolTip(
            "Keep what is selected, with a label and a note, in the "
            "annotations file beside the recording"
        )
        self.annotate_action.triggered.connect(self.choose_annotation)
        self.annotate_action.setEnabled(False)
        self.olympus_action = QAction("Import Olympus index marks…", self)
        self.olympus_action.setVisible(_olympus.api is not None)
        self.olympus_action.triggered.connect(self.import_olympus_marks)
        self.olympus_action.setEnabled(False)
        self.raven_action = QAction("Export annotations for &Raven…", self)
        self.raven_action.setToolTip(
            "Write the annotations as a selection table, in seconds and "
            "hertz, that Raven opens on the recording"
        )
        self.raven_action.triggered.connect(self.choose_raven_export)
        self.raven_action.setEnabled(False)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._show_view_menu)

        self.settings_action = QAction("Settings", self)
        self.settings_action.setCheckable(True)
        self.settings_action.setShortcut(QKeySequence("Ctrl+,"))
        self.settings_action.setToolTip(
            "Show or hide the settings of the picture, on the right (Ctrl+,)"
        )
        self.settings_action.toggled.connect(self._show_settings)
        self.addAction(self.settings_action)
        settings_button = QToolButton()
        settings_button.setDefaultAction(self.settings_action)

        controls = QHBoxLayout()
        for button in transport:
            controls.addWidget(button)
        controls.addSpacing(12)
        controls.addWidget(QLabel("Channel"))
        controls.addWidget(self.channel)
        controls.addStretch(1)
        controls.addWidget(settings_button)

        self.settings_panel = self._build_settings()
        self._settings_width = self.settings_panel.minimumWidth()
        self.settings_panel.hide()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.view)
        self.splitter.addWidget(self.settings_panel)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 1)  # the window's width is the view's
        self.splitter.setStretchFactor(1, 0)
        self.splitter.splitterMoved.connect(self._divider_moved)

        # The text changes while reading; its width must not ask for room, or
        # it resizes the view, which starts the reading again, without end.
        self.status.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.status.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.view.changed.connect(self._view_changed)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addLayout(controls)
        layout.addWidget(self.splitter, 1)
        # What tools put below the picture: see :meth:`add_below_view`.
        self._below_view = QVBoxLayout()
        self._below_view.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._below_view)
        layout.addWidget(self.info)
        layout.addWidget(self.status)

        self.message = QLabel()
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self.message.setMargin(24)
        self.message.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        self.addWidget(self.message)
        self.addWidget(content)
        self.show_message(hint)

    def _view_changed(self) -> None:
        text = self.view.describe()
        # What was saved, for as long as that is what is selected.
        if self._saved and self.view.selection == self._saved_selection:
            text = f"{self._saved} · {text}"
        if self.player.error:
            text = f"⚠ {self.player.error} · {text}"
        if self.annotations_error:
            text = f"⚠ {self.annotations_error} · {text}"
        elif self._annotation_notice:
            text = f"{self._annotation_notice} · {text}"
        for note in reversed(self._status_notes):
            said = note()
            if said:
                text = f"{said} · {text}"
        self.status.setText(text)
        self.info.show_for(self.source, self.view)
        self.annotate_action.setEnabled(
            self.sound is not None
            and self.view.selection is not None
            and self.annotations_file is not None
            and not self.annotations_error
        )
        self.olympus_action.setEnabled(
            self.sound is not None
            and self.annotations_file is not None
            and not self.annotations_error
            and not self.external_annotations
        )
        self.raven_action.setEnabled(
            self.annotations_file is not None
            and self.sound is not None
            and bool(self.annotations)
        )
        self.undo_action.setEnabled(bool(self._undone))
        self.redo_action.setEnabled(bool(self._redone))
        self.save_action.setEnabled(
            self.sound is not None
            and self.view.selection is not None
            and self._saver is None
        )
        self.save_reference_action.setEnabled(
            isinstance(self.sound, ReferenceSound) and self._saver is None
        )

    def _fill_channels(self, names: Sequence[str]) -> None:
        """Match the channel menu to the newly opened sound."""
        menu = self.channel.menu()
        menu.clear()
        everything = menu.addAction("All channels")
        everything.setEnabled(len(names) > 1)
        everything.triggered.connect(lambda: self.show_channels(range(len(names))))
        menu.addSeparator()
        self._channel_actions = []
        for name in names:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.triggered.connect(self._channels_ticked)
            self._channel_actions.append(action)
        self.show_channels(self.view.channels)

    def _channels_ticked(self) -> None:
        ticked = [i for i, a in enumerate(self._channel_actions) if a.isChecked()]
        # The last one cannot be taken away: its tick is put back.
        self.show_channels(ticked or self.view.channels)

    def show_channels(self, channels: Iterable[int]) -> None:
        """Show these channels of the sound, one below the other."""
        actions = self._channel_actions
        shown = sorted({c for c in channels if 0 <= c < len(actions)})
        if not shown:
            return
        for index, action in enumerate(actions):
            action.setChecked(index in shown)
        if len(shown) == len(actions) > 1:
            text = "All channels"
        elif len(shown) <= 3:
            text = ", ".join(actions[c].text() for c in shown)
        else:
            text = f"{len(shown)} channels"
        self.channel.setText(text)
        self.view.set_channels(shown)
        self._view_changed()

    def _listen(self) -> None:
        if self.player.feed is not None:
            self.player.feed.channels = self.view.played  # heard from here on

    # --- annotations -----------------------------------------------------

    @property
    def external_annotations(self) -> bool:
        """Whether the host manages annotations for the lifetime of this panel."""
        return self._external_annotations

    def set_external_annotations(
        self, annotations: Iterable[Annotation] | AnnotationFile
    ) -> None:
        """Replace the host's annotations for the current recording.

        Requires external mode and an open recording. An iterable is treated
        as unbound. A bound document must also match the recording layout.
        Validation precedes replacement. A highlight follows its ID.
        Opening or reloading a recording clears the supplied annotations.
        """
        if not self.external_annotations or self.sound is None:
            raise RuntimeError(
                "External annotations require an external panel with an open recording"
            )
        document = (
            annotations
            if isinstance(annotations, AnnotationFile)
            else AnnotationFile(tuple(annotations))
        )
        document.validate(self.sound)
        index = self.view.highlighted
        chosen = (
            self.annotations[index].id
            if index is not None and 0 <= index < len(self.annotations)
            else None
        )
        self._annotation_document = document
        self.annotations_error = ""
        self._display_document(chosen)

    def highlight_annotation(self, annotation_id: str | None) -> bool:
        """Highlight by ID without selecting or activating. Clear if absent or None."""
        if annotation_id is not None:
            for index, item in enumerate(self.annotations):
                if item.id == annotation_id:
                    self.view.set_highlighted(index)
                    return True
        self.view.set_highlighted(None)
        return False

    def _activate_annotation(self, x: float, y: float) -> None:
        index = self.view.annotation_at(x, y)
        if index is not None:
            self.view.set_highlighted(index)
            self.annotation_activated.emit(self.annotations[index].id)

    @property
    def annotation_document(self) -> AnnotationFile:
        """The complete document, including its source, user data and extensions."""
        return self._annotation_document

    def _load_annotations(self) -> None:
        """Open only the document for this exact source and variant."""
        self.annotations_error = self._annotation_notice = ""
        self._annotation_document = AnnotationFile()
        sound = self.sound
        path = (
            sound.source_path
            if sound is not None and not self.external_annotations
            else None
        )
        self.annotations_file = annotations_path(path, self.variant) if path else None
        if self.annotations_file is not None and sound is not None:
            try:
                if self.annotations_file.exists():
                    document = read_annotation_file(self.annotations_file, sound=sound)
                    status = document.compare_source(sound).status
                    if status == "unbound":
                        self._annotation_notice = (
                            "Unbound annotations · bounds checked only"
                        )
                    elif status == "compatible":
                        self._annotation_notice = "Annotations from a compatible source"
                else:
                    document = AnnotationFile.from_sound(sound)
                self._annotation_document = document
            except (OSError, ValueError) as e:
                self.annotations_error = f"Annotations cannot be read: {e}"
        self._display_document()

    def _display_document(self, highlighted: str | None = None) -> None:
        self.annotations = list(self.annotation_document.annotations)
        self._undone, self._redone = [], []
        self.view.set_annotations(self.annotations)
        self.highlight_annotation(highlighted)
        self.annotations_changed.emit()
        self.annotation_settings_changed.emit()
        self._view_changed()

    def _save_document(self, **changes: Any) -> bool:
        """Commit in-memory changes only after validation and a successful write."""
        if (
            self.external_annotations
            or self.annotations_file is None
            or self.annotations_error
            or self.sound is None
        ):
            return False
        try:
            document = dataclasses.replace(self.annotation_document, **changes)
            document.validate(self.sound)
            document.write(self.annotations_file)
        except (OSError, ValueError) as e:
            QMessageBox.warning(
                self, "Annotations", f"The annotations were not saved.\n\n{e}"
            )
            return False
        self._annotation_document = document
        return True

    def set_annotation_extension(
        self, name: str, data: Mapping[str, Any] | None
    ) -> bool:
        """Save one tool's document extension outside undo history. None removes it."""
        if self.annotations_file is None or self.annotations_error:
            return False
        extensions = dict(self.annotation_document.extensions)
        if data is None:
            if name not in extensions:
                return True
            del extensions[name]
        else:
            extensions[name] = data
        if not self._save_document(extensions=extensions):
            return False
        self.annotation_settings_changed.emit()
        return True

    @property
    def annotation_settings(self) -> Mapping[str, Any] | None:
        """The default settings extension for tools using the original panel API."""
        return self.annotation_document.extensions.get("settings")

    def set_annotation_settings(self, settings: Mapping[str, Any] | None) -> bool:
        """Set the default settings extension. New tools should use their own name."""
        return self.set_annotation_extension("settings", settings)

    def refuse_annotations(self, reason: str) -> None:
        """Do not use the annotations file of the recording, and say why.

        For a tool that finds in the file what it cannot work with, such as
        settings that are not its own: the annotations are not shown and the
        file is not written, as when it cannot be read.
        """
        self._annotation_document = AnnotationFile()
        self._annotation_notice = ""
        self.annotations_error = f"Annotations cannot be read: {reason}"
        self._display_document()

    def store_annotations(
        self, annotations: Sequence[Annotation], *, undoing: bool = False
    ) -> bool:
        """Write ``annotations`` to the file and show them; returns whether.

        They replace those there are, in the order given. What there was
        before can be had back with :meth:`undo`, unless this is an undo or
        redo itself (``undoing``).
        """
        if not self._save_document(annotations=tuple(annotations)):
            return False
        if not undoing:
            self._undone.append(self.annotations)
            self._redone = []
        self.annotations = list(self.annotation_document.annotations)
        self.view.set_annotations(self.annotations)
        self.annotations_changed.emit()
        self._view_changed()
        return True

    def undo(self) -> bool:
        """Take back the last change to the annotations; returns whether."""
        if not self._undone:
            return False
        before, now = self._undone[-1], self.annotations
        if not self.store_annotations(before, undoing=True):
            return False
        self._undone.pop()
        self._redone.append(now)
        self._view_changed()
        return True

    def redo(self) -> bool:
        """Make again the change last taken back by :meth:`undo`."""
        if not self._redone:
            return False
        after, now = self._redone[-1], self.annotations
        if not self.store_annotations(after, undoing=True):
            return False
        self._redone.pop()
        self._undone.append(now)
        self._view_changed()
        return True

    def annotate(self, label: str = "", note: str = "") -> bool:
        """Keep what is selected as an annotation; returns whether it was.

        It is written at once to the annotations file beside the recording,
        which is made if there was none. The annotation is of all channels.
        """
        selection, sound = self.view.selection, self.sound
        if sound is None or selection is None:
            return False
        annotation = Annotation.of(
            sound,
            selection.start,
            selection.stop,
            selection.low,
            selection.high,
            label=label,
            note=note,
        )
        return self._insert_annotation(annotation)

    def annotate_point(self, frame: float, label: str = "", note: str = "") -> bool:
        """Mark the nearest frame boundary on all channels without a duration."""
        if self.sound is None or not 0 <= frame <= self.sound.nframes:
            return False
        return self._insert_annotation(
            Annotation.of(self.sound, frame, label=label, note=note)
        )

    def import_olympus_marks(self) -> bool:
        """Review and append new recorder marks as one undoable edit."""
        sound, target = self.sound, self.annotations_file
        if sound is None or target is None or not self.olympus_action.isEnabled():
            return False
        document = self.annotation_document
        marks = _olympus.choose_marks(self, sound, self.annotations, target)
        if (
            not marks
            or self.sound is not sound
            or self.annotation_document is not document
        ):
            return False
        return self._insert_annotations(marks)

    def _insert_annotation(self, annotation: Annotation) -> bool:
        return self._insert_annotations([annotation])

    def _insert_annotations(self, additions: Sequence[Annotation]) -> bool:
        kept = sorted(
            [*self.annotations, *additions],
            key=lambda a: (a.start, a.start if a.stop is None else a.stop),
        )
        return self.store_annotations(kept)

    def remove_annotation(self, index: int) -> bool:
        """Remove an annotation unless it still has children."""
        if not 0 <= index < len(self.annotations):
            return False
        if self.annotation_editable and not self.annotation_editable(
            self.annotations[index]
        ):
            return False
        if any(a.parent == self.annotations[index].id for a in self.annotations):
            return False
        kept = self.annotations[:index] + self.annotations[index + 1 :]
        return self.store_annotations(kept)

    def select_annotation(self, index: int) -> None:
        """Select what an annotation marks."""
        if self.sound is None or not 0 <= index < len(self.annotations):
            return
        a, rate = self.annotations[index], self.sound.samplerate
        if a.stop is None:
            return  # the selection is always an interval
        if a.low is None or a.high is None:
            self.view.select(a.start, a.stop)
        else:
            self.view.select(a.start, a.stop, a.low * rate, a.high * rate)

    def edit_annotation(self, index: int, label: str, note: str) -> bool:
        """Give an annotation another label and note; returns whether it was.

        What it marks stays as it is, and so do columns of the file that are
        not the browser's.
        """
        if not 0 <= index < len(self.annotations):
            return False
        if self.annotation_editable and not self.annotation_editable(
            self.annotations[index]
        ):
            return False
        kept = list(self.annotations)
        kept[index] = dataclasses.replace(kept[index], label=label.strip(), note=note)
        return self.store_annotations(kept)

    def _show_view_menu(self, position: QPoint) -> None:
        _annotation_ui.show_view_menu(self, position)

    def choose_annotation(self) -> None:
        """Ask for a label and a note for what is selected, and keep it."""
        if not self.annotate_action.isEnabled():
            return
        answer = _annotation_ui.ask_annotation(self, "Annotate selection")
        if answer is not None:
            self.annotate(*answer)

    def choose_edit(self, index: int) -> None:
        """Ask for another label and note for an annotation, and keep them."""
        if (
            self.external_annotations
            or not 0 <= index < len(self.annotations)
            or self.annotations_error
        ):
            return
        annotation = self.annotations[index]
        answer = _annotation_ui.ask_annotation(
            self, "Edit annotation", annotation.label, annotation.note
        )
        if answer is not None and answer != (annotation.label, annotation.note):
            self.edit_annotation(index, *answer)

    def export_raven(self, target: str | Path, *, overwrite: bool = False) -> bool:
        """Write the annotations as a selection table of Raven; returns whether.

        As :func:`sound.write_raven_selections` does it: in seconds and hertz
        by the sample rate that the files state, which is what Raven reads.
        Use a .txt destination. Pass overwrite=True to replace an existing table.
        """
        if self.external_annotations or self.sound is None or not self.annotations:
            return False
        target = Path(target)
        try:
            if (
                self.annotations_file is not None
                and target.exists()
                and self.annotations_file.exists()
                and target.samefile(self.annotations_file)
            ):
                raise ValueError("Choose a destination other than the annotation file.")
            write_raven_selections(
                target, self.annotation_document, self.sound, overwrite=overwrite
            )
        except (OSError, ValueError) as e:
            QMessageBox.warning(
                self, "Export annotations for Raven", f"Nothing was written.\n\n{e}"
            )
            return False
        count = len(self.annotations)
        said = (
            f"Exported {count} annotation{'' if count == 1 else 's'} to {target.name}"
        )
        rate = file_samplerate(self.sound)
        if rate != self.sound.samplerate:
            # Not the seconds and hertz that are shown here.
            said += f", by the {rate:,.6g} Hz of the files as Raven reads them"
        self._saved, self._saved_selection = said, self.view.selection
        self._view_changed()
        return True

    def choose_raven_export(self) -> None:
        """Ask where to write the selection table for Raven, and write it."""
        if self.annotations_file is None or not self.annotations:
            return
        source = self.sound.source_path if self.sound is not None else None
        suggestion = raven_selections_path(
            self.annotations_file if self.variant or source is None else source
        )
        export = choose_export(
            self, "Export annotations for Raven", suggestion, wave=False, source=source
        )
        if export is not None:
            self.export_raven(export.target, overwrite=export.overwrite)

    # --- saving ----------------------------------------------------------

    def choose_save(self) -> None:
        """Ask where to save what is selected, and save it there."""
        view, sound = self.view, self.sound
        if sound is None or self.source is None or view.selection is None:
            return
        # Named after the recording and when the selection starts.
        seconds = view.selection.start / sound.samplerate
        if sound.start_datetime is not None:
            seconds = (view._origin() + seconds) % 86400
        when = _clock(seconds, 1).replace(":", "")
        stem = self.source.save_stem
        suggestion = stem.with_name(f"{stem.name}_{when.zfill(6)}.wav")
        export = choose_export(
            self, "Save selection as", suggestion, wave=True, source=sound.source_path
        )
        if export is None:
            return
        fill = None
        start, stop = self._frames_selected()
        covered = sum(
            max(0, min(e.stop, stop) - max(e.start, start)) for e in sound.coverage
        )
        if covered < stop - start:
            answer = QMessageBox.question(
                self,
                "Save selection as",
                "In a part of what is selected nothing was recorded.\n\n"
                "Write silence there?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            fill = 0
        self._start_save(export.target, export.overwrite, fill, export.check)

    def _save_reference(self) -> None:
        sound = self.sound
        if not isinstance(sound, ReferenceSound):
            return
        export = choose_export(
            self,
            "Save reference sound as",
            Path("reference-48k.wav"),
            wave=True,
            source=None,
        )
        if export is not None and self.sound is sound:
            self._start_save(
                export.target, export.overwrite, None, export.check, whole=True
            )

    def _frames_selected(self) -> tuple[int, int]:
        assert self.view.selection is not None
        return math.floor(self.view.selection.start), math.ceil(
            self.view.selection.stop
        )

    def save_selection(
        self, target: str | Path, *, overwrite: bool = False, fill: float | None = None
    ) -> bool:
        """Start writing the selected time to ``target``; returns whether it did.

        All channels and all frequencies are written, as
        :meth:`sound.Sound.write` does it. Passing ``overwrite=True`` permits
        replacing the destination audio and replacing or removing its sidecar
        without a dialog. The writing goes on while a window
        shows how far it is; :attr:`saved` is emitted when the file is there.
        """
        return self._start_save(Path(target), overwrite, fill)

    def _start_save(
        self,
        target: Path,
        overwrite: bool,
        fill: float | None,
        check_destination: Callable[[], None] | None = None,
        *,
        whole: bool = False,
    ) -> bool:
        if self.sound is None or self.source is None or self._saver is not None:
            return False
        if not whole and self.view.selection is None:
            return False
        start, stop = (0, self.sound.nframes) if whole else self._frames_selected()
        self._saved = ""
        self._saved_selection = self.view.selection
        self._saver = _Saver(
            self.source,
            target,
            start,
            stop,
            fill=fill,
            overwrite=overwrite,
            check_destination=check_destination,
        )
        self._saving = QProgressDialog(
            f"Saving to {target.name}…", "Stop", 0, 1000, self
        )
        self._saving.setWindowTitle(
            "Save reference sound as" if whole else "Save selection as"
        )
        self._saving.setWindowModality(Qt.WindowModality.WindowModal)
        self._saving.setMinimumDuration(400)  # not for what is done at once
        self._saving.setAutoClose(False)
        self._saving.setAutoReset(False)
        self._saving.canceled.connect(self._saver.stop)
        self._saver.start()
        self._save_poll.start()
        self._view_changed()
        return True

    def _look_at_saving(self) -> None:
        saver, dialog = self._saver, self._saving
        if saver is None:
            self._save_poll.stop()
            return
        if saver.is_alive():
            if dialog is not None and not dialog.wasCanceled():
                dialog.setValue(round(1000 * saver.done / saver.total))
            return
        self._save_poll.stop()
        self._saver = self._saving = None
        if dialog is not None:
            dialog.canceled.disconnect()
            dialog.close()
            dialog.deleteLater()
        if saver.error:
            QMessageBox.warning(
                self, "Save audio", f"Nothing was saved.\n\n{saver.error}"
            )
        elif not saver.stopped:
            seconds = saver.total / (self.sound.samplerate if self.sound else 1)
            result = saver.result
            assert result is not None
            duration = format_duration(seconds)
            self._saved = f"Saved {duration} to {result.audio_path.name}"
            if result.sidecar_path is not None:
                self._saved += f" and {result.sidecar_path.name}"
            self.saved.emit(result.audio_path)
        self._view_changed()

    def finish_saving(self, timeout: float = 30.0) -> bool:
        """Wait until what is being saved is saved; returns whether it was."""
        saver = self._saver
        if saver is None:
            return False
        saver.join(timeout)
        self._look_at_saving()
        return not (saver.is_alive() or saver.error or saver.stopped)

    # --- playing ---------------------------------------------------------

    def toggle_play(self) -> None:
        """Play what is selected, or else from the view on; pause; or go on.

        Without a selection it plays from the left of the view to the end of
        the sound, and the view goes along: see :meth:`_follow_player`.
        """
        player, view = self.player, self.view
        if self.sound is None or self.source is None:
            return
        if player.active:
            player.resume() if player.paused else player.pause()
            return
        if view.selection is not None:
            start, stop = view.selection.start, view.selection.stop
        else:
            start, stop = view.start, float(self.sound.nframes)
        # The frequencies to hear, if they are not all of them.
        self._play_band = None
        selection, settings = view.selection, view.settings
        if selection is not None and (
            selection.low > 0 or selection.high < self.sound.samplerate / 2
        ):
            self._play_band = (selection.low, selection.high)
        try:
            if self._play_sound is None:
                self._play_sound = self.source.open()
            feed = Feed(
                self._play_sound,
                math.floor(start),
                math.ceil(stop),
                view.played,
                band=self._play_band if settings.play_filtered else None,
                gain=settings.play_gain,
            )
        except Exception as e:  # anything a broken file can throw
            player.error = str(e)
            self._sync_player()
            return
        player.play(feed, settings.play_speed)

    def _follow_player(self) -> None:
        """Move the line to what is heard, and the view when it leaves that.

        The view goes on to what comes after it when the line passes its right
        side, as the pages of a book. It stays where it is if the line was not
        in it: who looks elsewhere while listening is left there.
        """
        view, feed, frame = self.view, self.player.feed, self.player.frame

        if feed is not None:
            page = playback_page(
                view.start, view.stop, view.playhead, frame, feed.pieces[-1][1]
            )
            if page is not None:
                view.set_view(*page)
        view.set_playhead(frame)

    def _sync_player(self) -> None:
        """Make the buttons and the line in the picture follow the player."""
        player = self.player
        playing = player.active and not player.paused
        self.play_action.setText("Pause" if playing else "Play")
        self.play_action.setIcon(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_MediaPause
                if playing
                else QStyle.StandardPixmap.SP_MediaPlay
            )
        )
        if playing:
            tip = "Pause (Space)"
        elif player.active:
            tip = "Go on playing (Space)"
        else:
            tip = (
                "Play what is selected, or from the left of the view onwards "
                "if nothing is selected (Space)"
            )
        self.play_action.setToolTip(tip)
        self.play_action.setEnabled(self.sound is not None)
        self.stop_action.setEnabled(player.active)
        self.view.set_playhead(player.frame)
        self._view_changed()

    # --- settings --------------------------------------------------------

    def _build_settings(self) -> QScrollArea:
        """The panel of settings: one box of widgets for each kind of setting."""
        self.overview = QComboBox()
        self.overview.addItem("Progressive", "progressive")
        self.overview.addItem("Complete", "complete")
        self.overview.setToolTip(
            "Progressive samples long views for fast browsing. Complete reads "
            "every sample and every fixed-grid spectrum. This can take time."
        )
        self.window_duration = QComboBox()
        self.window_duration.setEditable(True)
        self.window_duration.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        # Inline completion would change a typed duration to a longer preset.
        self.window_duration.setCompleter(None)  # type: ignore[arg-type]
        self.window_duration.addItems([str(ms) for ms in _WINDOW_PRESETS_MS])
        self.window_duration.setToolTip(
            "Choose or type a duration in milliseconds. Shorter windows show "
            "rapid changes more clearly. Longer windows distinguish nearby "
            "frequencies better. The browser rounds to the nearest frame."
        )
        self.window_frames = QLabel()
        self.padding = QComboBox()
        self.padding.addItem("None", 1)
        for times in (2, 4):
            self.padding.addItem(f"{times} × window", times)
        self.padding.setToolTip(
            "Zeros added to each window, to the length given, before its "
            "spectrum is taken. This draws the spectrum more smoothly along "
            "frequency; it does not tell frequencies apart any better, and "
            "takes that many times the work."
        )
        self.statistic = QComboBox()
        self.statistic.addItem("Mean", "mean")
        self.statistic.addItem("Maximum", "max")
        self.statistic.setToolTip(
            "What a pixel shows of the windows read for it: their mean, which "
            "is the background, or their maximum, which brings out short sounds."
        )
        self.colormap = QComboBox()
        for key, colormap in _COLORMAPS.items():
            self.colormap.addItem(colormap.label, key)
        self.auto_levels = QComboBox()
        self.auto_levels.addItem("Follow the view", True)
        self.auto_levels.addItem("Fixed", False)
        self.auto_levels.setToolTip(
            "Follow the view: the highest colour is the highest level in "
            "view, so every view uses all colours.\n"
            "Fixed: the colours stand for the same levels wherever you look, "
            "so that views can be compared."
        )
        self.db_range = QSpinBox()
        self.db_range.setRange(20, 140)
        self.db_range.setToolTip(
            "Decibels between the highest level in view and the lowest colour."
        )
        self.db_high = QSpinBox()
        self.db_high.setRange(-150, 20)
        self.db_high.setToolTip(
            "The level of the highest colour, in decibels relative to a "
            "sine that is as large as the recording can hold."
        )
        self.db_low = QSpinBox()
        self.db_low.setMinimum(-200)
        self.db_low.setToolTip(
            "The level of the lowest colour, in decibels relative to a "
            "sine that is as large as the recording can hold."
        )
        self.db_high_calibrated = QSpinBox()
        self.db_high_calibrated.setRange(-150, 300)
        self.db_low_calibrated = QSpinBox()
        self.db_low_calibrated.setMinimum(-200)
        for spin, which in (
            (self.db_high_calibrated, "highest"),
            (self.db_low_calibrated, "lowest"),
        ):
            spin.setToolTip(
                f"The level of the {which} colour for channels whose sidecar "
                "gives them a scale and a unit:\nin decibels relative to "
                "20 µPa if the unit is Pa, and to 1 of the unit otherwise."
            )
        for spin in (
            self.db_range,
            self.db_high,
            self.db_low,
            self.db_high_calibrated,
            self.db_low_calibrated,
        ):
            spin.setSingleStep(5)
            spin.setSuffix(" dB")
        self.play_speed = QComboBox()
        for text, speed in (
            ("2 ×", 2.0),
            ("1 ×", 1.0),
            ("1/2", 0.5),
            ("1/4", 0.25),
            ("1/8", 0.125),
            ("1/10", 0.1),
            ("1/16", 0.0625),
            ("1/32", 0.03125),
        ):
            self.play_speed.addItem(text, speed)
        self.play_speed.setToolTip(
            "How fast sound is played. Slower is also lower: at 1/2 everything "
            "is an octave down, which brings what is too high to hear within "
            "hearing.\nCounts from the next time that playing starts."
        )
        self.play_gain = QSpinBox()
        self.play_gain.setRange(-40, 100)
        self.play_gain.setSingleStep(5)
        self.play_gain.setSuffix(" dB")
        self.play_gain.setToolTip(
            "How much louder sound is played than it was recorded. What gets "
            "louder than the full scale is cut off, which is heard as "
            "distortion."
        )
        self.play_filtered = QCheckBox("Selected band only")
        self.play_filtered.setToolTip(
            "With frequencies selected in the spectrogram, play only those, "
            "so that soft sounds are not drowned by what is above and below."
        )
        self.play_stereo = QCheckBox("Stereo")
        self.play_stereo.setToolTip(
            "With more than one channel shown, play two of them: the one "
            "last clicked in and the one below it, the upper one on the left "
            "and the lower one on the right.\nOtherwise one channel is played, "
            "on both sides."
        )
        self.selection_info = QCheckBox("Selection details")
        self.selection_info.setToolTip(
            "Under the picture: where what is selected begins and ends, and "
            "measurements of it. They can be copied."
        )
        self.selection_labels = QCheckBox("Selection labels")
        self.selection_labels.setToolTip(
            "In the spectrogram, at the sides of what is selected: when it "
            "begins and ends, how long it is, and its highest and lowest "
            "frequency.\nWith several channels shown, in the one last "
            "clicked in."
        )
        self.annotations_shown = QCheckBox("Annotations")
        self.annotations_shown.setToolTip(
            "The annotations of the recording, each drawn around what it "
            "marks, with its label.\nPoint at one and press the right mouse "
            "button to select what it marks or to remove it."
        )
        self.guides = QCheckBox("Pointer guides")
        self.guides.setToolTip(
            "Follow time across all waveforms and spectrograms. At close zoom, "
            "point at a waveform to snap the guide to the nearest sample.\n"
            "Point at a spectrogram to compare levels at the same time and "
            "frequency in all visible channels. Each label shows the mean or "
            "highest level for that pixel, as set above.\n"
            "Levels are in decibels relative to a full-scale sine. For channels "
            "with a scale and unit, the reference is 20 µPa for Pa and 1 of "
            "the unit otherwise."
        )
        self.scale_bar = QCheckBox("Scale bar")
        self.scale_bar.setToolTip(
            "A bar of a round duration over the spectrogram, to see at a "
            "glance how much time the view holds."
        )

        # By the names of the fields of ViewSettings.
        self._widgets: dict[str, QComboBox | QSpinBox | QCheckBox] = {
            # ``annotations`` is what the panel holds of the recording.
            name: getattr(self, "annotations_shown" if name == "annotations" else name)
            for name in vars(ViewSettings())
            if name != "nfft"
        }
        inside = QWidget()
        boxes = QVBoxLayout(inside)
        boxes.setContentsMargins(6, 4, 6, 4)
        boxes.setSpacing(2)
        self._sections: dict[str, SettingsSection] = {}
        self._section_store: QSettings | None = None
        for key, title, expanded, rows in (
            (
                "spectrogram",
                "Spectrogram",
                True,
                (
                    ("Overview", self.overview),
                    ("Window (ms)", self.window_duration),
                    ("", self.window_frames),
                    ("Zero padding", self.padding),
                    ("Show", self.statistic),
                ),
            ),
            (
                "colours",
                "Colour scale",
                True,
                (
                    ("Colormap", self.colormap),
                    ("Levels", self.auto_levels),
                    ("Range", self.db_range),
                    ("Highest", self.db_high),
                    ("Lowest", self.db_low),
                    ("Highest,\ncalibrated", self.db_high_calibrated),
                    ("Lowest,\ncalibrated", self.db_low_calibrated),
                ),
            ),
            (
                "playing",
                "Playback",
                False,
                (
                    ("Speed", self.play_speed),
                    ("Gain", self.play_gain),
                    (None, self.play_filtered),
                    (None, self.play_stereo),
                ),
            ),
            (
                "also_show",
                "Overlays",
                False,
                (
                    (None, self.scale_bar),
                    (None, self.selection_labels),
                    (None, self.selection_info),
                    (None, self.annotations_shown),
                    (None, self.guides),
                ),
            ),
        ):
            box = QWidget()
            form = QFormLayout(box)
            form.setContentsMargins(6, 0, 4, 2)
            form.setVerticalSpacing(3)
            if key == "colours":
                self._levels_form = form
            for label, widget in rows:
                if label is None:
                    form.addRow(widget)
                else:
                    form.addRow(label, widget)
            if key == "spectrogram" and self._host_overview:
                form.setRowVisible(self.overview, False)
            section = SettingsSection(title, box, expanded=expanded)
            self._sections[key] = section
            boxes.addWidget(section)
        boxes.addStretch(1)
        self._settings_boxes = boxes  # tools add theirs: see add_settings
        self._settings_inside = inside
        width = self._settings_content_width()  # before hiding any level rows

        # A host-supplied overview must leave the standalone preference intact.
        if self._host_overview:
            del self._widgets["overview"]
        self._show(self.view.settings, _DEFAULT_WINDOW_MS)
        self.window_duration.currentIndexChanged.connect(self._commit_window)
        editor = self.window_duration.lineEdit()
        assert editor is not None
        editor.editingFinished.connect(self._commit_window)
        for widget in self._widgets.values():
            if isinstance(widget, QComboBox):
                widget.currentIndexChanged.connect(self._settings_edited)
            elif isinstance(widget, QSpinBox):
                widget.valueChanged.connect(self._settings_edited)
            else:
                widget.toggled.connect(self._settings_edited)

        panel = QScrollArea()  # there will be more settings than fit a window
        panel.setWidget(inside)
        panel.setWidgetResizable(True)
        panel.setFrameShape(QFrame.Shape.NoFrame)
        panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        panel.setMinimumWidth(width + panel.verticalScrollBar().sizeHint().width())
        return panel

    @property
    def window_ms(self) -> float:
        """Requested spectrogram window in milliseconds, independent of sample rate."""
        return self._window_ms

    def set_window_ms(self, milliseconds: float) -> None:
        """Set a positive duration. The resolved length is in view.settings.nfft."""
        if not math.isfinite(milliseconds) or milliseconds <= 0:
            raise ValueError("window duration must be finite and positive")
        changed = milliseconds != self._window_ms
        self._show_window(float(milliseconds))
        if changed:
            self._settings_edited()

    def _show_window(self, milliseconds: float) -> None:
        self._window_ms = milliseconds
        text = str(milliseconds).removesuffix(".0")
        with QSignalBlocker(self.window_duration):
            self.window_duration.setCurrentIndex(self.window_duration.findText(text))
            self.window_duration.setEditText(text)

    def _commit_window(self) -> None:
        try:
            duration = float(self.window_duration.currentText())
        except ValueError:
            duration = self._window_ms
        if not math.isfinite(duration) or duration <= 0:
            duration = self._window_ms
        self.set_window_ms(duration)

    def _resolve_window(self) -> int:
        """Keep the request across recordings, even when a display limit applies."""
        if self.sound is None:
            self.window_frames.clear()
            return ViewSettings().nfft
        rate = self.sound.samplerate
        raw = self._window_ms * rate / 1000
        requested = round(raw) if math.isfinite(raw) else _MAX_WINDOW_FRAMES + 1
        frames = max(4, min(requested, _MAX_WINDOW_FRAMES))
        label = f"{frames} frames"
        if frames != requested:
            label += f"\nLimited to {frames * 1000 / rate:.4g} ms"
        self.window_frames.setText(label)
        return frames

    def _show(self, settings: ViewSettings, window_ms: float) -> None:
        """Put ``settings`` in the widgets; what a widget cannot show it keeps."""
        self._show_window(window_ms)
        for name, widget in self._widgets.items():
            value = getattr(settings, name)
            with QSignalBlocker(widget):
                if isinstance(widget, QComboBox):
                    index = widget.findData(value)
                    if index >= 0:
                        widget.setCurrentIndex(index)
                elif isinstance(widget, QSpinBox):
                    widget.setValue(value)
                else:
                    widget.setChecked(value)
        self._settings_edited()

    def _settings_edited(self) -> None:
        # The lowest colour stays below the highest.
        with QSignalBlocker(self.db_low):
            self.db_low.setMaximum(self.db_high.value() - 5)
        with QSignalBlocker(self.db_low_calibrated):
            self.db_low_calibrated.setMaximum(self.db_high_calibrated.value() - 5)
        found = {}
        for name, widget in self._widgets.items():
            if isinstance(widget, QComboBox):
                found[name] = widget.currentData()
            elif isinstance(widget, QSpinBox):
                found[name] = widget.value()
            else:
                found[name] = widget.isChecked()
        settings = ViewSettings(nfft=self._resolve_window(), **found)
        self._show_level_rows(settings)
        self.view.apply(settings)
        self.settings_changed.emit()
        self._view_changed()  # the status line may say other things
        feed = self.player.feed
        if feed is not None:  # heard from here on; the speed stays as it is
            feed.gain = settings.play_gain
            band = self._play_band if settings.play_filtered else None
            if band != feed.band:
                feed.band = band
        if self._store is not None:
            self._store.setValue("window_ms", self._window_ms)
            for name, value in found.items():
                self._store.setValue(name, value)

    def _show_level_rows(self, settings: ViewSettings | None = None) -> None:
        """Show the levels that can be set for the recording that is shown.

        Fixed levels are set apart for channels that say what they measured
        and for those that do not; each only if the recording has such.
        """
        settings = settings or self.view.settings
        sound = self.sound
        calibrated = [
            _calibration(sound, c) is not None
            for c in range(sound.nchannels if sound else 0)
        ]
        fixed = not settings.auto_levels
        form = self._levels_form
        form.setRowVisible(self.db_range, settings.auto_levels)
        for spin in (self.db_high, self.db_low):
            form.setRowVisible(spin, fixed and not all(calibrated or [False]))
        for spin in (self.db_high_calibrated, self.db_low_calibrated):
            form.setRowVisible(spin, fixed and any(calibrated))

    def _show_settings(self, shown: bool) -> None:
        self.settings_panel.setVisible(shown)
        if shown:
            width = self._settings_width
            self.splitter.setSizes([max(self.splitter.width() - width, 1), width])
        if self._store is not None:
            self._store.setValue("panel/open", shown)

    def _divider_moved(self) -> None:
        self._settings_width = self.splitter.sizes()[1]
        if self._store is not None:
            self._store.setValue("panel/width", self._settings_width)

    def restore(self, store: QSettings) -> None:
        """Take settings and panel as ``store`` has them, and keep them there.

        Without this the panel starts with the defaults and remembers nothing.
        """
        self._store = None  # nothing is written back while reading

        def stored(name: str, default):
            try:
                return store.value(name, default, type=type(default))
            except (TypeError, ValueError):  # not written by us
                return default

        # A previous frame preference has no corresponding recording rate.
        window_ms = stored("window_ms", _DEFAULT_WINDOW_MS)
        if not math.isfinite(window_ms) or window_ms <= 0:
            window_ms = _DEFAULT_WINDOW_MS
        defaults = vars(ViewSettings())
        self._show(
            ViewSettings(**{n: stored(n, defaults[n]) for n in self._widgets}),
            window_ms,
        )
        self._settings_width = max(
            int(stored("panel/width", self._settings_width)),
            self.settings_panel.minimumWidth(),
        )
        self.restore_sections(store)
        shown = bool(stored("panel/open", False))
        self.settings_action.setChecked(shown)
        self._store = store
        self.restored.emit()

    # --- for tools -------------------------------------------------------

    @property
    def store(self) -> QSettings | None:
        """Where settings are kept between sessions, if :meth:`restore` was
        given one: a tool keeps its own there, under names of its own."""
        return self._store

    def add_below_view(self, widget: QWidget) -> None:
        """Put ``widget`` under the picture, over the selection details."""
        self._below_view.addWidget(widget)

    def restore_sections(self, store: QSettings) -> None:
        """Remember only section expansion when the host manages view settings."""
        self._section_store = store
        for key, section in self._sections.items():
            section.restore(store, f"panel/sections/{key}")

    def add_settings_section(
        self, key: str, title: str, widget: QWidget, *, expanded: bool = True
    ) -> SettingsSection:
        """Add a folding tool group with a stable, unique preference key."""
        if key in self._sections:
            raise ValueError(f"Duplicate settings section: {key}")
        section = SettingsSection(title, widget, expanded=expanded)
        self._sections[key] = section
        self.add_settings(section)
        if self._section_store is not None:
            section.restore(self._section_store, f"panel/sections/{key}")
        return section

    def add_settings(self, widget: QWidget) -> None:
        """Put ``widget``, a box of settings of a tool, last in the settings
        panel."""
        boxes = self._settings_boxes
        boxes.insertWidget(boxes.count() - 1, widget)  # before the stretch
        width = self._settings_content_width()
        width += self.settings_panel.verticalScrollBar().sizeHint().width()
        self._settings_width = max(self._settings_width, width)
        self.settings_panel.setMinimumWidth(
            max(self.settings_panel.minimumWidth(), width)
        )

    def _settings_content_width(self) -> int:
        # Keep the width stable even when the widest section starts folded.
        margins = self._settings_boxes.contentsMargins()
        widest = max(s.content.sizeHint().width() for s in self._sections.values())
        return max(
            self._settings_inside.sizeHint().width(),
            widest + margins.left() + margins.right(),
        )

    def add_status(self, note: Callable[[], str]) -> None:
        """Have the status line begin with what ``note`` returns, when it is
        not ``""``. Call :meth:`refresh_status` when it would say other things."""
        self._status_notes.append(note)
        self._view_changed()

    def refresh_status(self) -> None:
        """Make the status line and the actions say what is so now."""
        self._view_changed()

    # --- what is shown ---------------------------------------------------

    def open(self, path: str | Path) -> bool:
        """Replace the recording with an audio file or sidecar.

        On failure, show the error and return False. Keep the requested
        path for :meth:`reload`, with no active sound or annotations.
        """
        self._close_sound()
        self.path = Path(path)
        self.source = Source(path=self.path)
        self.title = self.source.name
        try:
            sound = self.source.open()
        except Exception as e:  # anything a broken file can throw
            self.source = None
            self._show_empty(f"Could not open {self.path}\n\n{e}")
            return False
        self._show_sound(sound)
        return True

    def reload(self, path: Path | None = None) -> bool:
        """Reopen the current path or follow a newly saved sidecar.

        Keep the view and selection in frames and Hz when the frame and
        channel counts match. A corrected rate can limit the frequency range.
        Return whether the recording was opened.
        """
        if path is None:
            path = self.path
        if path is None:
            return False
        view, before = self.view, self.sound
        shape = before and (before.nframes, before.nchannels)
        state = (view.start, view.stop, view.channels, view.channel, view.selection)
        if not self.open(path):
            return False
        after = self.sound
        if not shape or after is None:
            return True
        if shape == (after.nframes, after.nchannels):
            start, stop, channels, channel, selection = state
            self.show_channels(channels)
            view.listen(channel)
            view.set_view(start, stop)
            if selection is not None:
                view.select(
                    selection.start, selection.stop, selection.low, selection.high
                )
        return True

    def show_sound(self, sound: Sound, title: str | None = None) -> None:
        """Show ``sound``, which stays open when the panel lets go of it.

        Everything the panel does reads from ``sound`` itself, in threads of
        its own. ``title`` is what to call it; without one it is the name of
        its file, or else of the kind of Sound it is.
        """
        self._close_sound()
        self.path = None
        self.source = Source(sound=sound)
        self.title = title or self.source.name
        self._show_sound(sound)

    def _show_sound(self, sound: Sound) -> None:
        self.sound = sound
        # Resolve before the first overview request, including for embedded hosts.
        self.view.apply(
            dataclasses.replace(self.view.settings, nfft=self._resolve_window())
        )
        self._show_level_rows()
        self.view.set_sound(sound)
        self._load_annotations()
        self._fill_channels(sound.channel_names)
        self.setCurrentIndex(1)
        self._sync_player()
        self.changed.emit()

    def release(self) -> None:
        """Stop the panel's readers and playback and restore the initial hint.

        Close recordings opened by path and leave borrowed Sounds open.
        The panel can be reused or released again.
        """
        self.show_message(self._hint)

    def show_message(self, text: str) -> None:
        """Show ``text`` instead of a recording, and let go of the recording."""
        self._close_sound()
        self.path = self.source = None
        self.title = ""
        self._show_empty(text)

    def _show_empty(self, text: str) -> None:
        """Discard the previous document and history before notifying hosts."""
        self._load_annotations()
        self.message.setText(text)
        self.setCurrentIndex(0)
        self.changed.emit()

    def _close_sound(self) -> None:
        if self._saver is not None:  # what is being saved is not half saved
            self._saver.stop()
            self._saver.join()
            self._look_at_saving()
        self._saved = ""
        self.view.set_sound(None)  # ends the reading first
        self.player.stop()
        self.player.error = ""
        self.info.close_sound()
        if self.source is not None:
            for sound in (self._play_sound, self.sound):
                if sound is not None:
                    self.source.close(sound)
        self._play_sound = self.sound = None
        self._sync_player()
