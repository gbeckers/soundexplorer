"""Imports are explicit, undoable and confined to the source under review."""

import os
import struct
from unittest.mock import patch

import pytest
from conftest import chunk, ramp

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
olympus = pytest.importorskip("sound.olympus")

from PySide6.QtWidgets import QMessageBox

from sound import annotations_path, read_annotation_file
from soundexplorer.browser import BrowserWindow
from soundexplorer.explorer import ExplorerWindow


def header(number, marks=()):
    body = bytearray(972)
    body[12:16] = b"LS_5"
    struct.pack_into("<I", body, 28, number)
    body[38:62] = b"251230190000251230200000"
    body[522:676] = bytes([255]) * 154
    for i, ms in enumerate(marks):
        struct.pack_into("<I", body, 522 + i * 10, ms)
    body[676] = 0x31
    return chunk(b"olym", bytes(body))


def test_review_import_and_undo(app, make_wav):
    path = make_wav("marks.wav", ramp(44100, 2), 44100, extra=header(5, (0, 100)))
    original = path.read_bytes()
    window = BrowserWindow(path)
    panel = window.panel
    try:
        assert panel.olympus_action.isEnabled()
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
        ):
            panel.olympus_action.trigger()
        assert not annotations_path(path).exists()
        assert panel.annotate_point(100, "existing")
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Ok
        ):
            panel.olympus_action.trigger()
        saved = read_annotation_file(annotations_path(path))
        assert [a.start for a in saved.annotations] == [0, 100, 4410]
        assert saved.annotations[2].extensions["olympus"]["slot"] == 2
        assert panel.edit_annotation(0, "renamed", "")
        with patch.object(QMessageBox, "information") as info:
            assert not panel.import_olympus_marks()
            assert "already" in info.call_args.args[2]
        assert panel.undo() and panel.undo()
        assert [a.label for a in panel.annotations] == ["existing"]
        assert panel.redo() and len(panel.annotations) == 3
        assert path.read_bytes() == original
    finally:
        window.close()


def test_split_review_opens_only_an_unsaved_draft(app, make_wav, tmp_path, monkeypatch):
    monkeypatch.setattr(olympus, "_SPLIT_BYTES", 4000)
    monkeypatch.setattr(olympus, "_SPLIT_TOLERANCE", 0)
    first = make_wav("z.wav", ramp(1000, 2), 44100, extra=header(3))
    last = make_wav("a.wav", ramp(500, 2), 44100, extra=header(4))
    window = ExplorerWindow(tmp_path)
    try:
        window.tree.selectAll()
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Cancel
        ):
            assert not window.find_olympus_splits()
        assert not window.editor.segments
        with patch.object(
            QMessageBox, "exec", return_value=QMessageBox.StandardButton.Ok
        ):
            window._olympus_action.trigger()
        assert window.editor.segments == [[first], [last]]
        assert window.editor.check()
        assert not list(tmp_path.glob("*.yaml"))
    finally:
        window.close()
