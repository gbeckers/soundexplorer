"""Annotation label dialog and context menu for a browser panel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMenu,
    QVBoxLayout,
)

if TYPE_CHECKING:
    from ._panel import BrowserPanel


def ask_annotation(
    panel: BrowserPanel, title: str, label: str = "", note: str = ""
) -> tuple[str, str] | None:
    """Ask for a label and a note; ``None`` if the user would rather not."""
    dialog = QDialog(panel)
    dialog.setWindowTitle(title)
    label_box = QComboBox()
    label_box.setEditable(True)
    # Those used before in this recording, the last one first.
    used = dict.fromkeys(a.label for a in reversed(panel.annotations) if a.label)
    label_box.addItems(list(used))
    label_box.setCurrentText(label)
    note_line = QLineEdit(note)
    form = QFormLayout()
    form.addRow("Label", label_box)
    form.addRow("Note", note_line)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout = QVBoxLayout(dialog)
    layout.addLayout(form)
    layout.addWidget(buttons)
    label_box.setFocus()
    line = label_box.lineEdit()
    if line is not None:  # there is one: the box is editable
        line.selectAll()
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return label_box.currentText(), note_line.text()


def show_view_menu(panel: BrowserPanel, position: QPoint) -> None:
    """The menu of the right mouse button in the picture."""
    if panel.sound is None:
        return
    menu = QMenu(panel.view)
    index = panel.view.annotation_at(position.x(), position.y())
    if index is not None:
        annotation = panel.annotations[index]
        name = f"“{annotation.label}”" if annotation.label else "annotation"
        if not annotation.is_point:
            menu.addAction(f"Select {name}", lambda: panel.select_annotation(index))
        menu.setProperty("frame", round(panel.view.frame_at(position.x())))
        panel.annotation_menu.emit(menu, index)
        if not panel.external_annotations:
            editable = panel.annotation_editable is None or panel.annotation_editable(
                annotation
            )
            menu.addAction(
                "Edit label and note…", lambda: panel.choose_edit(index)
            ).setEnabled(editable)
            if any(a.parent == annotation.id for a in panel.annotations):
                menu.addAction("Remove the parts first").setEnabled(False)
            else:
                menu.addAction(
                    f"Remove {name}", lambda: panel.remove_annotation(index)
                ).setEnabled(editable)
        menu.addSeparator()
        menu.addAction(panel.view.describe_annotation(index)).setEnabled(False)
        menu.addSeparator()
    if panel.external_annotations:
        if index is not None:
            menu.exec(panel.view.mapToGlobal(position))
        return
    menu.addAction(panel.annotate_action)
    frame = panel.view.frame_at(position.x())
    if (
        panel.annotations_file
        and not panel.annotations_error
        and panel.view.start <= frame <= panel.view.stop
    ):

        def mark_point() -> None:
            answer = ask_annotation(panel, "Annotate point")
            if answer is not None:
                panel.annotate_point(frame, *answer)

        menu.addAction("Annotate point here…", mark_point)
    menu.exec(panel.view.mapToGlobal(position))
