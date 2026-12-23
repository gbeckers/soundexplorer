"""The tools of the lab, put on a browser panel of the explorer.

:class:`LabTools` gives a :class:`~soundexplorer.browser.BrowserPanel` the
annotation mode (see :mod:`soundlab._annotating`), the strip of exemplars
under the picture, and the Annotation section of the settings panel, which
says how edges are found in the sound. It keeps the settings they are found
with: those of the recording, which its annotations file holds, or else the
defaults, which last between sessions.

The explorer knows nothing of this: the panel is used through what it offers
to tools, so that it is the same panel with or without them.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from soundexplorer.browser import BrowserPanel

from ._annotating import Annotator
from ._boundaries import boundary_info, snap_settings, with_snap_settings
from ._corrections import derivation
from ._review import decision, reference
from ._snapform import SnapForm
from ._snapsettings import SnapSettings
from ._songreview import SongReview

__all__ = ["LabTools"]

# Under which the defaults are kept between sessions.
_DEFAULTS_KEYS = {"syllable": "snap/defaults", "song": "snap/song_defaults"}


class LabTools(QObject):
    """Annotation mode and its settings, on ``panel``.

    Make one for a panel, once; it lives as long as the panel does.
    :attr:`snap_changed` is emitted when the settings with which edges are
    found in the recording are other ones: see :attr:`settings`.
    """

    snap_changed = Signal()

    def __init__(self, panel: BrowserPanel) -> None:
        super().__init__(panel)
        self.panel = panel
        #: The settings with which edges are found in the recording, as its
        #: annotations file keeps them; ``None``: the defaults.
        self._own: dict[str, SnapSettings | None] = dict.fromkeys(_DEFAULTS_KEYS)
        #: The settings with which edges are found in a recording that has
        #: none of its own; kept between sessions.
        self._defaults = {key: SnapSettings() for key in _DEFAULTS_KEYS}
        #: Annotation mode: see :mod:`soundlab._annotating`.
        self.annotator = Annotator(panel, self)
        #: How edges are found in the recording: see :mod:`soundlab._snapform`.
        self.form = SnapForm()
        self.form.policy.currentIndexChanged.connect(self._policy_changed)
        self.form.edited.connect(self._edited)
        self.form.box_only.connect(self._box_only)
        self.form.reset.connect(lambda: self.set_own(None))
        self.form.made_default.connect(self._made_default)

        panel.add_below_view(self.annotator.strip_area)
        self.review = SongReview(self)
        self.section = None
        if hasattr(panel, "add_settings_section"):
            self.section = panel.add_settings_section(
                "annotation", self.form.title(), self.form
            )
            self.form.setTitle("")
            self.form.setFlat(True)
        else:  # Sound Explorer 0.1.0
            panel.add_settings(self.form)
        panel.add_status(self.annotator.describe)
        self.annotator.changed.connect(panel.refresh_status)
        self.annotator.changed.connect(self._show)
        panel.settings_changed.connect(self.annotator.refresh_strip)
        panel.annotation_settings_changed.connect(self._settings_read)
        panel.restored.connect(self._restored)
        # What the panel shows and keeps already.
        self._settings_read()
        if panel.store is not None:
            self._restored()

    # --- the settings ----------------------------------------------------

    @property
    def _level(self) -> str:
        return "song" if self.annotator.level == "song" else "syllable"

    @property
    def own(self) -> SnapSettings | None:
        """The recording override for the current level."""
        return self._own[self._level]

    @property
    def defaults(self) -> SnapSettings:
        """Session defaults for the current level."""
        return self._defaults[self._level]

    @property
    def settings(self) -> SnapSettings:
        """The settings with which edges are found in the recording now.

        Its own, as its annotations file keeps them, or else the defaults.
        """
        return self.own or self.defaults

    def set_own(self, settings: SnapSettings | None) -> bool:
        """Give the recording settings of its own, or ``None`` for the defaults.

        They are kept in its annotations file at once, without what can be
        undone: they say how edges are to be found, not where they are.
        Returns whether they were kept; not if the file could not be read,
        since it is not written over then.
        """
        document = with_snap_settings(
            self.panel.annotation_document, settings, level=self._level
        )
        kept = self.panel.set_annotation_extension(
            "soundlab", document.extensions.get("soundlab")
        )
        self._show()  # what is in use now, or still
        if kept:
            self.snap_changed.emit()
        return kept

    def _settings_read(self) -> None:
        """Take the settings of the recording as its annotations file has them."""
        panel = self.panel
        try:
            self._own = {
                level: snap_settings(panel.annotation_document, level=level)
                for level in _DEFAULTS_KEYS
            }
            for annotation in panel.annotations:
                boundary_info(annotation)
                decision(annotation)
                derivation(annotation)
                reference(annotation)
        except ValueError as e:
            # Not ours to find edges with, and not ours to write over.
            self._own = dict.fromkeys(_DEFAULTS_KEYS)
            panel.refuse_annotations(f"{panel.annotations_file}, soundlab: {e}")
            return
        self._show()

    def _restored(self) -> None:
        """Take the defaults as they are kept between sessions."""
        store = self.panel.store
        if store is None:
            return
        for level, key in _DEFAULTS_KEYS.items():
            try:
                text = store.value(key, "", type=str)
                self._defaults[level] = SnapSettings.from_text(str(text))
            except (TypeError, ValueError):
                self._defaults[level] = SnapSettings()
        self._show()
        self.snap_changed.emit()

    @property
    def explicit(self) -> bool:
        return self.form.policy.currentIndex() == 0

    def _policy_changed(self) -> None:
        if self.annotator.pending and self.annotator.pending.looked:
            self.annotator.set_box_settings(self.annotator.pending.settings)
        self._show()

    def _edited(self, settings: SnapSettings) -> None:
        """Settings were changed in the panel: of the box alone, or else of
        the recording."""
        if self.review.song_id:
            if self.annotator.pending is not None:
                self.annotator.set_box_settings(settings)
            else:
                self.review.edit(settings)
            return
        pending = self.annotator.pending
        if pending is not None and pending.settings is not None:
            self.annotator.set_box_settings(settings)
        else:
            self.set_own(settings)

    def _box_only(self, only: bool) -> None:
        if not self.annotator.set_box_settings(self.settings if only else None):
            self._show()  # no box: nothing to be only for

    def _made_default(self) -> None:
        self._defaults[self._level] = self.annotator.box_settings  # as shown
        store = self.panel.store
        if store is not None:
            store.setValue(_DEFAULTS_KEYS[self._level], self.defaults.as_text())
        self._show()
        self.snap_changed.emit()

    def _show(self) -> None:
        """Show the settings in use, and whose they are, in the settings panel."""
        if self.review.manual:
            return
        annotator = self.annotator
        replacing = bool(annotator.edit_reference)
        noise = annotator.level == "noise" or replacing
        self.form.policy.setVisible(self._level == "song" and not noise)
        self.form.policy.setEnabled(
            not (annotator.pending and annotator.pending.reference)
        )
        self.form.setEnabled(not noise and not self.panel.annotations_error)
        (self.section or self.form).setTitle(
            "Song background"
            if replacing
            else "Noise · kept as drawn"
            if noise
            else ("Song snapping" if self._level == "song" else "Syllable segmentation")
        )
        self.form.advanced_layout.setRowVisible(
            self.form.margin,
            not (self._level == "song" and self.explicit)
            and not self.review.fixed_margin,
        )
        if self.review.song_id:
            pending = annotator.pending
            self.review.defaults.setEnabled(pending is None and not noise)
            self.review.preview_button.setEnabled(pending is None and not noise)
            self.form.show_settings(
                annotator.box_settings if pending else self.review.settings,
                own=False,
                defaults=self.defaults,
                background=pending.background if pending else self.review.background,
            )
            if pending and pending.manual:
                self.form.setEnabled(False)
                self.form.background.setText(
                    "Manual placement uses no background estimate."
                )
                self.form.whose.setText(
                    "Manual syllable. Enter keeps the interval and Esc cancels it."
                )
                return
            self.form.whose.setText(
                "Settings for the drawn box. Enter keeps it and Esc cancels it."
                if pending
                else "Local preview settings. Apply saves them with each syllable."
            )
            return
        pending = annotator.pending if annotator.active else None
        description = pending.background if pending else ""
        if self._level == "song" and not description:
            if replacing:
                description = "Shift-drag a quiet interval and press Enter"
            elif self.panel.view.reference and self.panel.sound:
                region = self.panel.view.reference
                rate = self.panel.sound.samplerate
                description = f"song reference {region.start / rate:.3f}–{region.stop / rate:.3f} s"
            elif self.explicit:
                description = "Shift-drag a quiet interval after drawing the song"
            else:
                description = "automatic margins"
        self.form.show_settings(
            annotator.box_settings,
            own=self.own is not None,
            defaults=self.defaults,
            box=None if pending is None else pending.settings is not None,
            background=description,
        )

    # --- in a window -----------------------------------------------------

    def fill_menu(self, menu: QMenu, before: QAction | None = None) -> None:
        """Put the actions of annotation mode in ``menu``: at its end, or
        before the action ``before``."""
        annotator = self.annotator
        groups = (
            [annotator.mode_action],
            [*annotator.level_actions, annotator.reuse_action],
            [annotator.preview_action, self.review.manual_action, self.review.action],
            annotator.show_actions,
        )
        for group in groups:
            if before is None:
                menu.addActions(group)
                menu.addSeparator()
            else:
                menu.insertActions(before, group)
                menu.insertSeparator(before)
