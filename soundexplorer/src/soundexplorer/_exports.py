"""Confirm the final filenames affected by a browser export."""

from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from sound import SIDECAR_SUFFIX

type _Identity = tuple[int, int, int, int] | None


def _identity(path: Path) -> _Identity:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Choose a regular file, not a link or directory.\n{path}")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


@dataclass(frozen=True)
class Export:
    """The destinations as they were when the user authorized the export."""

    target: Path
    files: dict[Path, _Identity]

    @property
    def overwrite(self) -> bool:
        return any(identity is not None for identity in self.files.values())

    def check(self) -> None:
        for path, identity in self.files.items():
            if _identity(path) != identity:
                raise ValueError(f"The destination changed. Choose it again.\n{path}")


def choose_export(
    parent: QWidget, title: str, suggestion: Path, *, wave: bool, source: Path | None
) -> Export | None:
    """Ask once, after completing the suffix and checking for a paired sidecar."""
    suffixes = (".wav", ".wave", ".bwf") if wave else (".txt",)
    description = (
        "WAVE files (*.wav *.wave *.bwf)" if wave else "Raven selection tables (*.txt)"
    )
    # Native macOS save dialogs can ignore DontConfirmOverwrite.
    name, _ = QFileDialog.getSaveFileName(
        parent,
        title,
        str(suggestion),
        description,
        "",
        QFileDialog.Option.DontConfirmOverwrite
        | QFileDialog.Option.DontUseNativeDialog,
    )
    if not name:
        return None
    target = Path(name)
    if not target.suffix:
        target = target.with_suffix(suffixes[0])
    if target.suffix.lower() not in suffixes:
        QMessageBox.warning(
            parent, title, f"Choose a filename ending in {' or '.join(suffixes)}."
        )
        return None

    try:
        files = {target: _identity(target)}
        changes = []
        if files[target] is not None:
            changes.append(f"Replace the existing file\n{target}")
        if wave:
            sidecar = target.with_name(target.stem + SIDECAR_SUFFIX)
            files[sidecar] = _identity(sidecar)
            if files[sidecar] is not None:
                changes.append(
                    f"Replace or remove the existing sidecar\n{sidecar}\n"
                    "Its current metadata will be lost, even if the new audio needs no sidecar."
                )
        # Avoid offering to replace the open recording. The sound writer
        # also protects component files of composite recordings.
        if source is not None and source.exists():
            for path, identity in files.items():
                if identity is not None and path.samefile(source):
                    raise ValueError(
                        f"Choose a destination outside the open recording.\n{path}"
                    )
        export = Export(target, files)
        if changes:
            answer = QMessageBox.question(
                parent,
                title,
                "\n\n".join([*changes, "Continue?"]),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return None
            export.check()
        return export
    except (OSError, ValueError) as error:
        QMessageBox.warning(parent, title, str(error))
        return None
