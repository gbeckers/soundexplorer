"""Review recorder metadata before changing annotations or a sidecar draft."""

from __future__ import annotations

from collections.abc import Sequence
from importlib import import_module
from pathlib import Path
from threading import Event
from types import ModuleType
from typing import Any

from PySide6.QtCore import QObject, Qt, QThreadPool, Signal
from PySide6.QtWidgets import QInputDialog, QMessageBox, QProgressDialog, QWidget

from sound import Annotation, Sound, format_duration

# Sound Explorer also runs with earlier releases of sound.
api: ModuleType | None
try:
    api = import_module("sound.olympus")
except ModuleNotFoundError as exc:
    if exc.name != "sound.olympus":
        raise
    api = None


def choose_marks(
    parent: QWidget, sound: Sound, existing: Sequence[Annotation], target: Path
) -> list[Annotation]:
    """Only return new points after explicit confirmation of the destination."""
    if api is None:
        return []
    title = "Import Olympus index marks"
    try:
        marks = api.index_annotations(sound)
    except (ValueError, OSError) as exc:
        QMessageBox.warning(parent, title, str(exc))
        return []
    known = [a.extensions["olympus"] for a in existing if "olympus" in a.extensions]
    new = [a for a in marks if a.extensions["olympus"] not in known]
    if not new:
        message = (
            "All index marks are already present."
            if marks
            else "No Olympus index marks found."
        )
        QMessageBox.information(parent, title, message)
        return []
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(title)
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    points = "point annotation" if len(new) == 1 else "point annotations"
    dialog.setText(f"Add {len(new)} {points} to {target.name}?")
    dialog.setInformativeText(
        "Positions use milliseconds from the start of each file. "
        "Existing annotations are kept. Undo removes the import in one step."
    )
    dialog.setDetailedText(
        "\n".join(f"{a.label} · {a.note} · frame {a.start}" for a in new)
    )
    dialog.setStandardButtons(
        QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
    )
    dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
    return new if dialog.exec() == QMessageBox.StandardButton.Ok else []


class _Search(QObject):
    finished = Signal()

    def __init__(self, sources: Sequence[Path]) -> None:
        super().__init__()
        self.sources = sources
        self.cancelled = Event()
        self.error = ""
        self.results: list[Any] = []

    def run(self) -> None:
        assert api is not None
        try:
            self.results = api.suggest_splits(
                self.sources, cancelled=self.cancelled.is_set
            )
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
        finally:
            self.finished.emit()


def choose_split(parent: QWidget, sources: Sequence[Path]) -> tuple[Path, ...]:
    """Scan selected files off the GUI thread, then choose one unsaved take."""
    if api is None:
        return ()
    title = "Find Olympus split recordings"
    search = _Search(sources)
    progress = QProgressDialog("Reading recording headers…", "Cancel", 0, 0, parent)
    progress.setWindowTitle(title)
    progress.canceled.connect(progress.reject)
    search.finished.connect(progress.accept, Qt.ConnectionType.QueuedConnection)
    QThreadPool.globalInstance().start(search.run)
    accepted = progress.exec()
    progress.deleteLater()
    if not accepted:
        search.cancelled.set()
        return ()
    if search.error:
        QMessageBox.warning(parent, title, search.error)
        return ()
    if not search.results:
        QMessageBox.information(
            parent,
            title,
            "No matching LS-5 splits found. You can still use New recording from selection.",
        )
        return ()
    choices = [
        f"{i}. {take.start} · {len(take.files)} files · {take.files[0].name} … {take.files[-1].name}"
        for i, take in enumerate(search.results, 1)
    ]
    take = search.results[0]
    if len(choices) > 1:
        choice, ok = QInputDialog.getItem(
            parent, title, "Review a likely LS-5 recording", choices, 0, False
        )
        if not ok:
            return ()
        take = search.results[choices.index(choice)]
    dialog = QMessageBox(parent)
    dialog.setWindowTitle(title)
    dialog.setTextFormat(Qt.TextFormat.PlainText)
    dialog.setText(
        f"Open {len(take.files)} files as consecutive stereo segments in a new draft?"
    )
    dialog.setInformativeText(
        f"LS-5 · {take.samplerate:g} Hz · {take.bits} bit\n"
        f"{take.files[0].name} … {take.files[-1].name}\n"
        f"File numbers {take.first_number}–{take.first_number + len(take.files) - 1}\n"
        f"Recorder clock {take.start} to {take.end}\n"
        f"Audio duration {format_duration(take.nframes / take.samplerate)}\n"
        f"Clock interval minus audio duration {take.clock_difference:+.3f} s\n\n"
        "Check the file list and recorder clock. Missing ends and pauses cannot "
        "be ruled out. No time correction or gaps will be applied."
    )
    dialog.setDetailedText("\n".join(map(str, take.files)))
    dialog.setStandardButtons(
        QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
    )
    dialog.setDefaultButton(QMessageBox.StandardButton.Cancel)
    return take.files if dialog.exec() == QMessageBox.StandardButton.Ok else ()
