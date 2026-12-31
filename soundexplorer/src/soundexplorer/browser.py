"""Browser: a recording as a spectrogram and oscillogram that can be zoomed.

:class:`BrowserPanel` is the widget, :class:`BrowserWindow` that widget as a
window of its own. Nothing is computed beforehand or kept on disk: each view
is built from the windows of sound needed for the pixels on screen, coarse at
first and refined while the view stays the same (see :mod:`soundexplorer._scan`).
That makes a recording of many hours as quick to open as a short one.

Scroll to zoom at the pointer, drag to move, Home for the whole recording.
Shift-drag selects: a stretch of time and a band of frequencies in the
spectrogram, a stretch of time alone in the oscillogram. Ctrl-drag selects a
stretch of time alone wherever it is done. The sides and corners of what is
selected can be dragged to change it; small squares mark the sides. Enter
zooms to what is selected, and Escape or a Shift-click or Ctrl-click lets go
of it. Space plays what is selected, or from the left of the view onwards if
nothing is, and pauses it. When what is heard leaves the view on the right,
the view goes on to what comes next.
Frequencies are zoomed with Ctrl and the wheel, or with the wheel on the
frequency axis, which can also be dragged to move them and double-clicked to
see all again. Shift-Enter zooms to what is selected in frequency as well.
The Channel button says which channels are shown, one below the other. All of
them are drawn to the same scale, so that they can be compared, and what is
selected is selected in all. The channel that is played is the one last
clicked in; its name is lit. With Stereo in the settings it and the one below
it are played, on the left and on the right.
How the picture is made is set in a panel on the right, which is hidden until
the Settings button is pressed.

Annotations of the recording are drawn in the spectrogram. What is selected
is kept as one, with a label and a note, with Ctrl+L; the right mouse button
on one selects what it marks, changes its label and note, or takes it away.
Annotations that are parts of others, as other programs make them, are shown
as they are: the one that others are parts of as a bar over its band, and
pointing at one says its level, what it is a part of and its flags.

Other programs build on the panel: what they may use of it is under
"for tools" in :class:`BrowserPanel`.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

from PySide6.QtCore import QEventLoop, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QDragEnterEvent, QDropEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QMainWindow,
    QTextBrowser,
)

from sound import Sound

from ._navigation import Selection
from ._panel import BrowserPanel
from ._qt import application
from ._readers import Source
from ._reference import EVENTS, TITLE, TRAIN, ReferenceSound
from ._render import ViewSettings, colormap_colors
from ._view import SpectrogramView
from .inspector import _FILE_FILTER
from .sections import SettingsSection

__all__ = [
    "BrowserPanel",
    "BrowserWindow",
    "Selection",
    "SettingsSection",
    "Source",
    "SpectrogramView",
    "ViewSettings",
    "application",
    "browse",
    "colormap_colors",
    "main",
    "take_options",
]

_HINT = "Open an audio file or sidecar with File ▸ Open, or drop one here.\nTry File ▸ Open reference sound for an example."


def _properties() -> QTextBrowser:
    """List nominal values independently of the current view and measurements."""
    rows = []
    for event in EVENTS:
        if event in TRAIN:
            if event == TRAIN[0]:
                rows.append(
                    "<tr><td>6.000–6.900</td><td>10 impulses<br>100 ms apart</td>"
                    "<td>±0.5</td><td>Both</td></tr>"
                )
            continue
        when = f"{event.start_ms / 1000:.3f}"
        if event.stop_ms is not None:
            when += f"–{event.stop_ms / 1000:.3f}"
        signal = ", ".join(map(str, event.tones)) or "Impulse"
        if event.sweep_to is not None:
            signal += f" → {event.sweep_to}"
        channel = "Both" if event.channel is None else f"ch{event.channel}"
        rows.append(
            f"<tr><td>{when}</td><td>{signal}</td><td>{event.amplitude:g}</td><td>{channel}</td></tr>"
        )
    text = QTextBrowser()
    text.setHtml(
        "<b>10 seconds · 48 kHz · stereo</b><br>Start playback at low volume."
        "<p>Use a 10 ms window without padding for 100 Hz bins. "
        "Zoom into the first impulse to check frame 24000. "
        "Compare the sweep at 5.500 s with 10000 Hz.</p>"
        "<table cellpadding='2'><tr><th>Time (s)</th><th>Signal (Hz)</th>"
        "<th>Peak (FS)</th><th>Channel</th></tr>"
        + "".join(rows)
        + "</table><p>Peak per tone or signed impulse amplitude. "
        "The train alternates signs, starting positive.</p>"
        "<p>Use <b>View ▸ Show reference markers</b> to compare the picture "
        "with the expected times and frequencies.</p>"
    )
    return text


class BrowserWindow(QMainWindow):
    """Main window showing one recording in a :class:`BrowserPanel`.

    ``source`` is the path of an audio file or sidecar, or a Sound; a Sound
    is left open when the window closes. :attr:`closed` is emitted then.
    """

    closed = Signal()
    #: What the program is called in the title of the window.
    program_name = "Sound Browser"

    def __init__(
        self, source: str | Path | Sound | None = None, title: str | None = None
    ) -> None:
        super().__init__()
        self.resize(1200, 700)
        self.setAcceptDrops(True)
        self.panel = BrowserPanel(_HINT)
        self.setCentralWidget(self.panel)
        self._build_menus()
        self.panel.changed.connect(self._sync)
        self._sync()
        if isinstance(source, Sound):
            self.panel.show_sound(source, title)
        elif source is not None:
            self.panel.open(source)

    def _build_menus(self) -> None:
        def action(text: str, slot, shortcut=None) -> QAction:
            act = QAction(text, self)
            act.triggered.connect(slot)
            if shortcut is not None:
                act.setShortcut(shortcut)
            return act

        view = self.panel.view
        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(
            action("&Open…", self.choose_file, QKeySequence.StandardKey.Open)
        )
        self.open_reference_action = action(
            "Open reference sound", self._open_reference
        )
        file_menu.addAction(self.open_reference_action)
        file_menu.addAction(self.panel.save_reference_action)
        file_menu.addAction(self.panel.save_action)
        file_menu.addAction(self.panel.annotate_action)
        file_menu.addAction(self.panel.olympus_action)
        file_menu.addAction(self.panel.raven_action)
        file_menu.addSeparator()
        file_menu.addAction(action("&Quit", self.close, QKeySequence.StandardKey.Quit))

        view_menu = self.menuBar().addMenu("&View")
        self._view_actions = [
            action("Zoom &in", lambda: view.zoom(0.5), QKeySequence.StandardKey.ZoomIn),
            action(
                "Zoom &out", lambda: view.zoom(2.0), QKeySequence.StandardKey.ZoomOut
            ),
            action("&Whole recording", view.show_all, QKeySequence("Ctrl+0")),
            action(
                "Zoom to &selection",
                lambda: view.zoom_to_selection(),
                QKeySequence("Ctrl+E"),
            ),
            action(
                "Zoom to selection, also in &frequency",
                lambda: view.zoom_to_selection(band=True),
                QKeySequence("Ctrl+Shift+E"),
            ),
            action(
                "&All frequencies",
                view.show_all_frequencies,
                QKeySequence("Ctrl+Shift+0"),
            ),
        ]
        view_menu.addActions(self._view_actions)
        view_menu.addSeparator()
        view_menu.addAction(self.panel.settings_action)
        self.markers = QAction("Show reference markers", self, checkable=True)
        self.markers.toggled.connect(view.set_reference_markers)
        view_menu.addAction(self.markers)
        self.properties = QDockWidget("Reference sound properties", self)
        self.properties.setObjectName("reference-properties")
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.properties)
        self.properties.hide()
        view_menu.addAction(self.properties.toggleViewAction())

        #: The menu of annotating; a tool puts its own actions in it too.
        self.annotate_menu = self.menuBar().addMenu("&Annotate")
        self.annotate_menu.addAction(self.panel.annotate_action)
        self.annotate_menu.addAction(self.panel.olympus_action)
        self.annotate_menu.addAction(self.panel.raven_action)
        self.annotate_menu.addSeparator()
        self.annotate_menu.addAction(self.panel.undo_action)
        self.annotate_menu.addAction(self.panel.redo_action)

        play_menu = self.menuBar().addMenu("&Play")
        play_menu.addAction(self.panel.play_action)
        play_menu.addAction(self.panel.stop_action)

    def _open_reference(self) -> None:
        self.panel.show_sound(ReferenceSound(), TITLE)
        self.panel.view.show_all_frequencies()

    def _sync(self) -> None:
        """Make title and menus follow what the panel shows."""
        panel = self.panel
        self.setWindowTitle(
            f"{panel.title} — {self.program_name}" if panel.title else self.program_name
        )
        for act in self._view_actions:
            act.setEnabled(panel.sound is not None)
        reference = isinstance(panel.sound, ReferenceSound)
        self.panel.save_reference_action.setVisible(reference)
        self.markers.setVisible(reference)
        self.properties.toggleViewAction().setVisible(reference)
        if reference:
            if self.properties.widget() is None:
                self.properties.setWidget(_properties())
            self.properties.show()
            self.resizeDocks([self.properties], [385], Qt.Orientation.Horizontal)
        else:
            self.markers.setChecked(False)
            self.properties.hide()

    def choose_file(self) -> None:
        source = self.panel.source
        start = str(source.save_stem.parent) if source else ""
        name, _ = QFileDialog.getOpenFileName(
            self, "Open audio file or sidecar", start, _FILE_FILTER
        )
        if name:
            self.panel.open(name)

    def closeEvent(self, event) -> None:
        self.panel.release()
        event.accept()
        self.closed.emit()

    # --- drag and drop --------------------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        self.panel.open(event.mimeData().urls()[0].toLocalFile())


_open_windows: set[BrowserWindow] = set()  # those of browse(), while they are open


def _keeps_running() -> bool:
    """Whether Qt goes on by itself after this: in IPython or Jupyter it can.

    There the window can stay open while the session goes on, if the session
    runs Qt between its commands. That is what ``%gui qt`` asks for, and what
    is asked for here if it was not.
    """
    ipython = sys.modules.get("IPython")
    shell = ipython.get_ipython() if ipython is not None else None
    if shell is None:
        return False

    def running() -> bool:
        kernel = getattr(shell, "kernel", None)
        if kernel is not None:  # Jupyter
            return getattr(kernel, "eventloop", None) is not None
        return str(getattr(shell, "active_eventloop", None)).startswith("qt")

    if not running():
        try:
            shell.enable_gui("qt")
        except Exception:  # then the window is waited for instead
            return False
    return running()


def browse(
    source: str | Path | Sound,
    *,
    title: str | None = None,
    block: bool | None = None,
) -> BrowserWindow | None:
    """Open a browser window on ``source``; see :func:`soundexplorer.browse`."""
    if QApplication.instance() is None:
        if (
            sys.platform.startswith("linux")
            and not os.environ.get("QT_QPA_PLATFORM")
            and not os.environ.get("DISPLAY")
            and not os.environ.get("WAYLAND_DISPLAY")
        ):
            # Qt would end the whole session here, not raise.
            raise RuntimeError(
                "browse() opens a window on the computer that runs Python, "
                "and that computer has no display"
            )
        application(sys.argv[:1])
    if not isinstance(source, Sound) and not Path(source).exists():
        raise FileNotFoundError(str(source))
    window = BrowserWindow(source, title)
    window.panel.restore(QSettings("sound", "browser"))
    _open_windows.add(window)
    window.closed.connect(lambda: _open_windows.discard(window))
    window.show()
    window.raise_()
    if block is None:
        block = not _keeps_running()
    if not block:
        return window
    loop = QEventLoop()
    window.closed.connect(loop.quit)
    loop.exec()
    return None


def take_options(
    argv: Sequence[str], names: Iterable[str] = ("variant",)
) -> tuple[list[str], dict[str, str]]:
    """Take ``--NAME VALUE`` and ``--NAME=VALUE`` out of ``argv``, for each
    of ``names``: what is left of ``argv``, and the values by name."""
    rest: list[str] = []
    options: dict[str, str] = {}
    names = {f"--{name}": name for name in names}
    i = 0
    while i < len(argv):
        word = argv[i]
        name, is_, value = word.partition("=")
        if name in names and is_:
            options[names[name]] = value
        elif word in names and i + 1 < len(argv):
            options[names[word]] = argv[i + 1]
            i += 1
        else:
            rest.append(word)
        i += 1
    return rest, options


def main(argv: Sequence[str] | None = None) -> int:
    """Run the browser; an optional first argument is the file to show.

    ``--variant NAME`` keeps the annotations in ``<filename>.<NAME>.annot.json``,
    apart from those of others.
    """
    argv, options = take_options(list(sys.argv if argv is None else argv))
    app = application(argv)
    window = BrowserWindow()
    panel = window.panel
    panel.variant = options.get("variant") or None
    if len(argv) > 1:
        panel.open(argv[1])
    panel.restore(QSettings("sound", "browser"))
    window.show()
    return app.exec()
