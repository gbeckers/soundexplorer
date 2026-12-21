"""Browser export dialogs and protection of recordings and annotations."""

import os

import pytest
from conftest import ramp

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QFileDialog, QMessageBox

from sound import open_sound, write_sidecar
from soundexplorer.browser import BrowserPanel


@pytest.fixture
def panel(app, make_wav):
    panel = BrowserPanel()
    try:
        assert panel.open(make_wav("original.wav", ramp(1000)))
        panel.view.select(100, 300)
        yield panel
    finally:
        panel.release()


@pytest.fixture
def dialogs(monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: pytest.fail("unexpected confirmation")
    )

    def choose(path, answer=None):
        def filename(*args):
            assert args[-1] & QFileDialog.Option.DontConfirmOverwrite
            return str(path), ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", filename)
        prompts = []
        if answer is not None:

            def confirm(parent, title, text, buttons, default):
                assert default == QMessageBox.StandardButton.Cancel
                prompts.append(text)
                return answer

            monkeypatch.setattr(QMessageBox, "question", confirm)
        return prompts

    return choose, warnings


@pytest.mark.parametrize("existing", ["audio", "sidecar", "both"])
def test_save_confirms_all_affected_files_once(panel, tmp_path, dialogs, existing):
    choose, warnings = dialogs
    target = tmp_path / "excerpt.wav"
    sidecar = tmp_path / "excerpt.sound.yaml"
    if existing != "sidecar":
        target.write_bytes(b"old audio")
    if existing != "audio":
        sidecar.write_bytes(b"old metadata")
    before = {p: p.read_bytes() for p in (target, sidecar) if p.exists()}

    prompts = choose(tmp_path / "excerpt", QMessageBox.StandardButton.Cancel)
    panel.choose_save()
    assert len(prompts) == 1
    for path in before:
        assert str(path) in prompts[0]
    if sidecar in before:
        assert "remove" in prompts[0]
    assert panel._saver is None
    assert {p: p.read_bytes() for p in (target, sidecar) if p.exists()} == before

    prompts = choose(tmp_path / "excerpt", QMessageBox.StandardButton.Yes)
    panel.choose_save()
    assert panel.finish_saving()
    assert len(prompts) == 1 and not warnings
    with open_sound(target) as part:
        assert part.nframes == 200
    assert not sidecar.exists()


def test_save_new_file_and_cancel_picker(panel, tmp_path, dialogs):
    choose, warnings = dialogs
    choose("")
    panel.choose_save()
    assert panel._saver is None
    choose(tmp_path / "excerpt")
    panel.choose_save()
    assert panel.finish_saving()
    assert (tmp_path / "excerpt.wav").is_file() and not warnings


def test_reject_wrong_formats_and_open_recording(panel, tmp_path, dialogs):
    choose, warnings = dialogs
    assert panel.annotate("call")
    original = panel.path
    before = original.read_bytes()
    choose(tmp_path / "excerpt.mp3")
    panel.choose_save()
    assert ".wav" in warnings.pop()
    assert not (tmp_path / "excerpt.mp3").exists()
    choose(original)
    panel.choose_save()
    assert "open recording" in warnings.pop()
    assert panel._saver is None
    panel.choose_raven_export()
    assert ".txt" in warnings.pop()
    assert not panel.export_raven(original, overwrite=True)
    assert original.read_bytes() == before


def test_save_cannot_remove_the_source_sidecar(panel, tmp_path, dialogs):
    choose, warnings = dialogs
    source = write_sidecar(panel.path, tmp_path / "session.sound.yaml")
    before = source.read_bytes()
    assert panel.open(source)
    panel.view.select(100, 200)
    choose(tmp_path / "session.wav")
    panel.choose_save()
    assert "open recording" in warnings.pop()
    assert source.read_bytes() == before and not (tmp_path / "session.wav").exists()


def test_new_sidecar_after_confirmation_cancels_pending_save(
    panel, tmp_path, dialogs, monkeypatch
):
    from soundexplorer._readers import _Saver

    choose, warnings = dialogs
    target = tmp_path / "excerpt.wav"
    target.write_bytes(b"original")
    sidecar = tmp_path / "excerpt.sound.yaml"
    choose(target, QMessageBox.StandardButton.Yes)
    run = _Saver.run

    def change_then_write(saver):
        sidecar.write_bytes(b"new metadata")
        run(saver)

    monkeypatch.setattr(_Saver, "run", change_then_write)
    panel.choose_save()
    assert not panel.finish_saving()
    assert "destination changed" in warnings.pop()
    assert target.read_bytes() == b"original"
    assert sidecar.read_bytes() == b"new metadata"


def test_raven_export_requires_permission_to_replace_table(panel, tmp_path, dialogs):
    choose, warnings = dialogs
    assert panel.annotate("call")
    target = tmp_path / "table.txt"
    target.write_bytes(b"old table")
    assert not panel.export_raven(target)
    assert "already exists" in warnings.pop()
    prompts = choose(tmp_path / "table", QMessageBox.StandardButton.Cancel)
    panel.choose_raven_export()
    assert len(prompts) == 1 and str(target) in prompts[0]
    assert target.read_bytes() == b"old table"
    choose(tmp_path / "table", QMessageBox.StandardButton.Yes)
    panel.choose_raven_export()
    assert "call" in target.read_text(encoding="utf-8")
    alias = tmp_path / "notes.TXT"
    alias.hardlink_to(panel.annotations_file)
    assert not panel.export_raven(alias, overwrite=True)
    assert "annotation file" in warnings.pop()
    assert alias.samefile(panel.annotations_file)


def test_raven_rechecks_table_after_question(panel, tmp_path, dialogs, monkeypatch):
    choose, warnings = dialogs
    assert panel.annotate("call")
    target = tmp_path / "table.txt"
    target.write_bytes(b"old")
    choose(target)

    def change(*args):
        target.write_bytes(b"another writer")
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", change)
    panel.choose_raven_export()
    assert "destination changed" in warnings.pop()
    assert target.read_bytes() == b"another writer"
