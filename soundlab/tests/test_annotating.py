"""Annotation mode of the browser: marking songs and syllables from the keyboard."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("yaml")
pytest.importorskip("soundexplorer")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from sound import Annotation, AnnotationFile, read_annotation_file, read_annotations
from soundexplorer.browser import take_options
from soundlab import SnapSettings, boundary_info, snap_settings, with_snap_settings
from soundlab.lab import LabBrowserWindow

RATE = 48000
SLACK = 0.004 * RATE  # the window, the smoothing and a pixel or two
# The syllables in the right channel: (start, stop, Hz). The left has noise.
SYLLABLES = [(0.30, 0.34, 4000), (0.39, 0.43, 4000), (0.48, 0.52, 3000)]
TRILL = [(0.60 + 0.02 * i, 0.61 + 0.02 * i, 5000) for i in range(6)]
NONE = Qt.KeyboardModifier.NoModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier
CONTROL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def wav(make_wav):
    rng = np.random.default_rng(3)
    channels = 0.001 * rng.standard_normal((RATE, 2))
    for start, stop, hz in SYLLABLES + TRILL:
        a, b = round(start * RATE), round(stop * RATE)
        t = np.arange(b - a) / RATE
        fade = np.sin(np.minimum(1, np.minimum(t, t[::-1]) / 0.001) * np.pi / 2)
        channels[a:b, 1] += 0.3 * np.sin(2 * np.pi * hz * t) * fade
    return make_wav("rec.wav", channels.astype("float32"), RATE, bits=32, floating=True)


@pytest.fixture
def window(app, wav):
    window = LabBrowserWindow(wav)
    window.show()
    panel = window.panel
    panel.show_channels([1])
    panel.view.listen(1)
    app.processEvents()
    assert panel.view.finish()
    window.tools.annotator.set_active(True)
    window.tools.annotator.set_level("syllable")  # free annotation
    yield window
    window.close()


def file_of(wav):
    return wav.with_name("rec.wav.annot.json")


def point(view, seconds, hz):
    return QPoint(round(view._x_of(seconds * RATE)), round(view._y_of(hz)))


def draw(view, start, stop, low, high):
    """Shift and drag a box from (start, high) to (stop, low)."""
    QTest.mousePress(view, Qt.MouseButton.LeftButton, SHIFT, point(view, start, high))
    QTest.mouseMove(view, point(view, stop, low))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, SHIFT, point(view, stop, low))


def key(view, k, modifiers=NONE):
    QTest.keyClick(view, k, modifiers)


def near(frame, seconds):
    return abs(frame - seconds * RATE) < SLACK


def test_a_box_is_looked_in_and_kept_with_its_label(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    draw(view, 0.27, 0.37, 3000, 5000)
    assert view.rough is not None and near(view.rough.start, 0.27)
    assert near(view.selection.start, 0.30) and near(view.selection.stop, 0.34)
    assert "Edges found" in panel.status.text()
    assert view.selection_channel == 1  # drawn in its own lane alone
    key(view, Qt.Key.Key_A)
    key(view, Qt.Key.Key_Return)
    (kept,) = read_annotations(file_of(wav))
    assert (kept.level, kept.label, kept.channel, boundary_info(kept).method) == (
        "syllable",
        "A",
        1,
        "snap",
    )
    assert boundary_info(kept).settings == SnapSettings()
    assert view.annotation_outline(kept) == "solid"
    assert len(kept.id) == 32 and kept.parent == ""
    assert kept.low * RATE == pytest.approx(3000, rel=0.05)
    assert near(kept.start, 0.30) and near(kept.stop, 0.34)
    assert annotator.chosen == 0 and view.highlighted == 0 and view.rough is None
    assert "Not inside a song" in panel.status.text()
    # The next box gets the same label until another is given.
    draw(view, 0.36, 0.46, 3000, 5000)
    assert annotator.pending.label == "A"


def test_syllables_are_parts_of_their_song(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    annotator.level_actions[0].trigger()  # songs
    assert annotator.level == "song"
    draw(view, 0.2, 0.85, 2000, 7000)
    draw(view, 0.05, 0.15, 4000, 4000)
    key(view, Qt.Key.Key_1)
    key(view, Qt.Key.Key_Return)
    annotator.cancel()
    annotator.set_level("syllable")
    draw(view, 0.37, 0.45, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    song, syllable = read_annotations(file_of(wav))
    assert (song.level, song.label) == ("song", "1")
    assert near(song.start, 0.30) and near(song.stop, 0.71)
    assert syllable.parent == song.id and near(syllable.start, 0.39)
    annotator.choose(0)
    assert not annotator.remove()
    assert not annotator.split()
    assert list(read_annotations(file_of(wav))) == [song, syllable]


def test_tab_keeps_the_box_and_places_the_next(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    draw(view, 0.27, 0.37, 3000, 5000)
    key(view, Qt.Key.Key_A)
    key(view, Qt.Key.Key_Tab)
    pending = annotator.pending
    assert pending is not None and not pending.looked
    assert near(pending.rough.start, 0.34) and near(pending.rough.stop, 0.44)
    assert "Enter to look in it" in panel.status.text()
    key(view, Qt.Key.Key_B)
    key(view, Qt.Key.Key_Return)  # looks in it
    assert annotator.pending.looked and near(view.selection.start, 0.39)
    assert len(panel.annotations) == 1
    key(view, Qt.Key.Key_Return)  # keeps it
    first, second = read_annotations(file_of(wav))
    assert (first.label, second.label) == ("A", "B")
    assert near(second.start, 0.39) and near(second.stop, 0.43)


def test_edges_moved_by_hand_are_said_to_be(window, wav):
    view = window.panel.view
    draw(view, 0.27, 0.37, 3000, 5000)
    x = round(view._x_of(view.selection.start))
    y = round(view._y_of(4000))
    QTest.mousePress(view, Qt.MouseButton.LeftButton, NONE, QPoint(x, y))
    QTest.mouseMove(view, QPoint(x - 20, y))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, NONE, QPoint(x - 20, y))
    assert view.selection.start < 0.30 * RATE - SLACK
    key(view, Qt.Key.Key_Return)
    (kept,) = read_annotations(file_of(wav))
    info = boundary_info(kept)
    assert (info.method, info.settings) == ("manual", None)
    assert info.previous.method == "snap"
    assert near(info.previous.result.start, 0.30)
    assert view.annotation_outline(kept) == "accent"


def test_the_annotation_chosen_is_labelled_flagged_moved_and_removed(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    for start, stop, _ in SYLLABLES[:2]:
        draw(view, start - 0.03, stop + 0.03, 3000, 5000)
        key(view, Qt.Key.Key_A)
        key(view, Qt.Key.Key_Return)
    key(view, Qt.Key.Key_Escape)
    assert annotator.chosen is None and view.selection is None
    assert view.selection_channel is None
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, NONE, point(view, 0.32, 4000))
    assert annotator.chosen == 0 and view.highlighted == 0
    key(view, Qt.Key.Key_C)
    key(view, Qt.Key.Key_S, SHIFT)
    key(view, Qt.Key.Key_O, SHIFT)
    key(view, Qt.Key.Key_O, SHIFT)
    first = read_annotations(file_of(wav))[0]
    assert (first.label, first.flags, boundary_info(first).method) == (
        "C",
        {"shifted"},
        "snap",
    )
    # Its end, dragged later.
    x, y = round(view._x_of(view.selection.stop)), round(view._y_of(4000))
    QTest.mousePress(view, Qt.MouseButton.LeftButton, NONE, QPoint(x, y))
    QTest.mouseMove(view, QPoint(x + 15, y))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, NONE, QPoint(x + 15, y))
    moved = read_annotations(file_of(wav))[0]
    assert moved.stop > first.stop and (boundary_info(moved).method, moved.id) == (
        "manual",
        first.id,
    )
    assert annotator.chosen == 0
    key(view, Qt.Key.Key_BracketRight)
    assert annotator.chosen == 1
    key(view, Qt.Key.Key_BracketLeft)
    key(view, Qt.Key.Key_Delete)
    assert [a.start for a in read_annotations(file_of(wav))] == [
        panel.annotations[0].start
    ]
    assert annotator.chosen is None
    # Taken back, all of it, one change at a time.
    assert panel.undo() and len(read_annotations(file_of(wav))) == 2
    assert (
        panel.undo()
        and boundary_info(read_annotations(file_of(wav))[0]).method == "snap"
    )
    assert (
        panel.redo()
        and boundary_info(read_annotations(file_of(wav))[0]).method == "manual"
    )
    assert panel.undo_action.isEnabled() and panel.redo_action.isEnabled()


def test_undo_finds_the_annotation_chosen_again(window):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    for start, stop, _ in reversed(SYLLABLES[:2]):  # the later first
        draw(view, start - 0.03, stop + 0.03, 3000, 5000)
        key(view, Qt.Key.Key_Return)
    assert annotator.chosen == 0  # the earlier, kept last, comes first
    panel.undo()
    assert annotator.chosen is None  # it is not there any more
    panel.redo()
    annotator.choose(1)  # the later, kept first
    chosen = panel.annotations[1].id
    panel.undo()  # the earlier goes: the later is the first now
    assert annotator.chosen == 0 and panel.annotations[0].id == chosen
    panel.redo()
    assert annotator.chosen == 1 and view.highlighted == 1


def test_a_trill_is_split_into_its_elements(window, wav):
    view = window.panel.view
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_D)
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotations(file_of(wav))
    assert len(parts) == len(TRILL)
    for part, (start, stop, _) in zip(parts, TRILL, strict=True):
        assert near(part.start, start) and near(part.stop, stop)
        assert (part.label, boundary_info(part).method, part.level) == (
            "D",
            "split",
            "syllable",
        )
    assert len({p.id for p in parts}) == len(TRILL)
    assert "Split into 6" in window.panel.status.text()


def test_noise_is_kept_as_drawn_and_is_the_floor_after(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    annotator.set_level("noise")
    draw(view, 0.05, 0.15, 3000, 5000)
    assert view.rough is None and near(view.selection.start, 0.05)
    key(view, Qt.Key.Key_Return)
    (noise,) = read_annotations(file_of(wav))
    assert (noise.level, boundary_info(noise).method) == ("noise", "manual")
    annotator.set_level("syllable")
    # A box with no room in it for a floor: the noise gives one.
    draw(view, 0.305, 0.335, 3000, 5000)
    assert annotator.pending.estimate is not None
    assert (
        annotator.pending.estimate.open_start and annotator.pending.estimate.open_stop
    )


def test_nothing_found_is_kept_as_drawn(window, wav):
    panel = window.panel
    view = panel.view
    draw(view, 0.05, 0.15, 3000, 5000)
    assert "Nothing found" in panel.status.text()
    key(view, Qt.Key.Key_Return)
    (kept,) = read_annotations(file_of(wav))
    assert boundary_info(kept).method == "manual" and near(kept.start, 0.05)


def test_keys_without_annotation_mode_are_the_views(window, wav):
    panel = window.panel
    view = panel.view
    window.tools.annotator.mode_action.trigger()  # off
    assert not window.tools.annotator.active
    assert "Annotation mode ended" in panel.status.text()
    draw(view, 0.27, 0.37, 3000, 5000)
    assert view.rough is None and near(view.selection.start, 0.27)
    key(view, Qt.Key.Key_A)
    key(view, Qt.Key.Key_Return)  # zooms to the selection
    assert not file_of(wav).exists()
    assert near(view.start, 0.27 - 0.005)


def test_flags_and_keys_that_are_not_there(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    key(view, Qt.Key.Key_S, SHIFT)
    assert "Draw a box or choose" in panel.status.text()
    draw(view, 0.27, 0.37, 3000, 5000)
    key(view, Qt.Key.Key_Q, SHIFT)
    assert "No flag on Shift+Q" in panel.status.text()
    key(view, Qt.Key.Key_Delete)
    assert "Choose an annotation first" in panel.status.text()
    assert annotator.pending is not None  # still there
    key(view, Qt.Key.Key_BracketRight)
    assert "No syllables yet" in panel.status.text()


def test_another_recording_lets_go_of_the_box(window, wav, make_wav):
    panel = window.panel
    draw(panel.view, 0.27, 0.37, 3000, 5000)
    assert window.tools.annotator.pending is not None
    other = make_wav("other.wav", np.zeros((RATE, 1), dtype="int16"), RATE)
    panel.open(other)
    assert (
        window.tools.annotator.pending is None and window.tools.annotator.chosen is None
    )
    assert window.tools.annotator.active


def test_annotators_and_their_files(app, wav):
    assert take_options(
        ["b", "--annotator", "hb", "rec.wav", "--variant=hanna"],
        ("annotator", "variant"),
    ) == (
        ["b", "rec.wav"],
        {"annotator": "hb", "variant": "hanna"},
    )
    window = LabBrowserWindow()
    panel = window.panel
    panel.variant = "hanna"
    window.tools.annotator.annotator = "hb"
    window.tools.annotator.set_active(True)
    panel.open(wav)
    panel.show_channels([1])
    window.show()
    app.processEvents()
    view = panel.view
    view.listen(1)
    draw(view, 0.27, 0.37, 3000, 5000)
    draw(view, 0.05, 0.15, 4000, 4000)
    key(view, Qt.Key.Key_Return)
    assert panel.annotations_file == wav.with_name("rec.wav.hanna.annot.json")
    (kept,) = read_annotations(panel.annotations_file)
    assert kept.annotator == "hb"
    assert not file_of(wav).exists()
    window.close()


# --- the exemplar strip and how levels are drawn ------------------------------


def test_a_thumbnail_shows_a_tone_in_its_row():
    from soundlab._exemplars import thumbnail_levels

    t = np.arange(round(0.05 * RATE)) / RATE
    tone = np.sin(2 * np.pi * 4000 * t)
    levels = thumbnail_levels(tone, RATE, 2000, 6000, columns=40, rows=41)
    assert levels.shape == (41, 40)
    # The highest row first: 4 kHz is in the middle.
    assert abs(int(levels.mean(axis=1).argmax()) - 20) <= 1
    assert levels.max() == pytest.approx(0, abs=1.5)  # a full-scale sine
    # A stretch shorter than a window is still shown.
    assert thumbnail_levels(tone[:50], RATE, 0, 24000, columns=5).shape[1] == 5
    with pytest.raises(ValueError, match="one channel"):
        thumbnail_levels(np.zeros((10, 2)), RATE, 0, 1, 3)


def test_the_strip_shows_the_first_of_each_label(window, app):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    strip = annotator.strip
    assert not annotator.strip_area.isHidden()
    assert strip.exemplars == [] and "No syllables yet" in strip.empty
    labels = [Qt.Key.Key_A, Qt.Key.Key_A, Qt.Key.Key_B]  # B is at 3 kHz
    for (start, stop, _), label in zip(SYLLABLES, labels, strict=True):
        draw(view, start - 0.03, stop + 0.03, 2500, 5000)
        key(view, label)
        key(view, Qt.Key.Key_Return)
    shown = [(e.label, e.count, e.index) for e in strip.exemplars]
    assert shown == [("A", 2, 0), ("B", 1, 2)]
    assert strip.current == "B"  # the label last given
    # One time scale: equally long syllables, equally wide thumbnails.
    widths = {e.image.width() for e in strip.exemplars}
    assert len(widths) == 1 and widths.pop() > 100
    # One frequency scale: the 3 kHz syllable's brightest row is lower.
    rows = [
        int(np.argmax((e.pixels & 0xFF).astype(float).mean(axis=1)))
        for e in strip.exemplars
    ]
    assert rows[0] < rows[1]  # rows count from the top: B is lower
    # Clicking a thumbnail chooses its annotation.
    cell = strip._cells()[1]
    QTest.mouseClick(strip, Qt.MouseButton.LeftButton, NONE, cell.center().toPoint())
    assert annotator.chosen == 2 and strip.current == "B"
    key(view, Qt.Key.Key_A)  # relabelled: B is no longer used
    assert [(e.label, e.count) for e in strip.exemplars] == [("A", 3)]
    # Another level, another strip; and none outside annotation mode.
    annotator.set_level("song")
    assert strip.exemplars == [] and "No songs yet" in strip.empty
    annotator.set_active(False)
    assert annotator.strip_area.isHidden()


def test_levels_can_be_hidden_and_are_drawn_their_own_way(window, app):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    assert view.span_levels == {"song"} and view.hatched_levels == {"noise"}
    assert view.flag_marks["shifted"] == "S"
    annotator.set_level("song")
    draw(view, 0.2, 0.85, 2000, 7000)
    draw(view, 0.05, 0.15, 4000, 4000)
    key(view, Qt.Key.Key_1)
    key(view, Qt.Key.Key_F, SHIFT)
    key(view, Qt.Key.Key_Return)
    annotator.cancel()
    annotator.set_level("syllable")
    draw(view, 0.27, 0.37, 3000, 5000)
    key(view, Qt.Key.Key_S, SHIFT)
    key(view, Qt.Key.Key_Return)
    key(view, Qt.Key.Key_Escape)
    inside = (view._x_of(0.32 * RATE), view._y_of(4000))
    levels = [a.level for a in panel.annotations]
    song, syllable = levels.index("song"), levels.index("syllable")
    assert view.annotation_at(*inside) == syllable  # not its song
    songs = annotator.show_actions[0]
    syllables = annotator.show_actions[1]
    syllables.setChecked(False)
    assert view.hidden_levels == {"syllable"}
    assert view.annotation_at(*inside) == song
    songs.setChecked(False)
    assert view.annotation_at(*inside) is None
    shown = window.grab().toImage()
    songs.setChecked(True)
    syllables.setChecked(True)
    assert window.grab().toImage() != shown


# --- the settings with which edges are found --------------------------------


def test_settings_of_a_recording_are_kept_in_its_file(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    assert window.tools.settings == SnapSettings() and window.tools.own is None
    assert not form.use_defaults.isEnabled() and "defaults" in form.whose.text()
    draw(view, 0.27, 0.37, 3000, 5000)
    assert annotator.pending.estimate.settings == SnapSettings()

    # Changed in the panel: the box is looked in again, with them.
    form.threshold_db.setValue(20)
    chosen = SnapSettings(threshold_db=20)
    assert window.tools.own == chosen == annotator.pending.estimate.settings
    assert near(view.selection.start, 0.30) and near(view.selection.stop, 0.34)
    assert form.use_defaults.isEnabled() and "own" in form.whose.text()
    # Kept at once, though nothing is annotated yet.
    assert snap_settings(read_annotation_file(file_of(wav))) == chosen
    key(view, Qt.Key.Key_Return)
    kept = read_annotation_file(file_of(wav))
    assert snap_settings(kept) == chosen == boundary_info(kept.annotations[0]).settings

    # Setting them is not a change that is undone.
    assert panel.undo()
    assert snap_settings(read_annotation_file(file_of(wav))) == chosen

    # Back to the defaults: none are kept.
    form.use_defaults.click()
    assert window.tools.own is None and window.tools.settings == SnapSettings()
    assert snap_settings(read_annotation_file(file_of(wav))) is None
    assert form.threshold_db.value() == 12


def test_a_recording_is_opened_with_its_own_settings(app, wav):
    own = SnapSettings(threshold_db=9, dip_db=6, window=256, hop=32)
    with_snap_settings(AnnotationFile(), own).write(file_of(wav))
    window = LabBrowserWindow(wav)
    form = window.tools.form
    window.tools.annotator.set_level("syllable")
    assert window.tools.settings == own == window.tools.annotator.settings
    assert form.settings() == own
    assert (form.threshold_db.value(), form.dip_db.value()) == (9, 6)
    assert form.window_size.currentData() == 256 and form.hop.currentData() == 32
    assert form.decay_db.text() == "Off"
    window.close()


def test_settings_in_a_file_that_are_not_those_of_a_snap(app, wav):
    """The file is not read then, and so not written over."""
    settings = {**SnapSettings().as_dict(), "loud": 3}
    AnnotationFile(
        extensions={"soundlab": {"version": 1, "snap_settings": settings}}
    ).write(file_of(wav))
    text = file_of(wav).read_text()
    window = LabBrowserWindow(wav)
    panel = window.panel
    assert "Annotations cannot be read" in panel.status.text()
    assert "unknown soundlab fields: ['loud']" in panel.status.text()
    assert window.tools.own is None and window.tools.settings == SnapSettings()
    assert not window.tools.set_own(SnapSettings(threshold_db=20))
    assert file_of(wav).read_text() == text
    window.close()


def test_defaults_are_made_and_kept_between_sessions(app, wav, make_wav, tmp_path):
    from PySide6.QtCore import QSettings

    store = QSettings(str(tmp_path / "browser.ini"), QSettings.Format.IniFormat)
    window = LabBrowserWindow(wav)
    panel, form = window.panel, window.tools.form
    panel.restore(store)
    form.dip_db.setValue(8)
    assert not form.make_default.isEnabled() or window.tools.own is not None
    form.make_default.click()
    assert window.tools.defaults == SnapSettings(dip_db=8)
    assert not form.make_default.isEnabled()
    window.close()

    other = make_wav("other.wav", np.zeros((RATE, 1), dtype="float32"), RATE)
    window = LabBrowserWindow(other)
    window.panel.restore(store)
    # A recording with none of its own finds edges with the defaults.
    assert window.tools.own is None
    assert window.tools.settings == SnapSettings(dip_db=8)
    assert window.tools.form.dip_db.value() == 8
    assert not other.with_name("other.wav.annot.json").exists()  # nothing to keep
    window.close()


def test_dips_set_in_the_panel_split_what_gaps_do_not(window, wav):
    panel = window.panel
    view, form = panel.view, window.tools.form
    form.min_gap.setValue(50)  # longer than the gaps of the trill: one sound
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_R, CONTROL)
    assert len(read_annotations(file_of(wav))) == 1
    assert panel.undo()
    form.dip_db.setValue(6)
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotations(file_of(wav))
    assert len(parts) == len(TRILL)
    for part, (start, _, _) in zip(parts, TRILL, strict=True):
        assert near(part.start, start)
    assert all(
        boundary_info(p).method == "split" and boundary_info(p).settings.dip_db == 6
        for p in parts
    )


def test_the_window_and_its_step_stay_possible(app):
    from soundlab._snapform import SnapForm

    form = SnapForm()
    seen = []
    form.edited.connect(seen.append)
    form.hop.setCurrentIndex(form.hop.findData(128))
    form.window_size.setCurrentIndex(form.window_size.findData(64))
    assert seen[-1].window == 64 and seen[-1].hop == 64
    assert form.hop.currentData() == 64


def test_digits_that_a_widget_does_not_show_are_kept(app):
    from soundlab._snapform import SnapForm

    form = SnapForm()
    odd = SnapSettings(threshold_db=12.34, min_gap=0.0012345, window=200)
    form.show_settings(odd, own=True, defaults=SnapSettings())
    assert form.settings() == odd  # 200 is offered, being what it is
    form.min_duration.setValue(4)
    assert form.settings() == SnapSettings(
        threshold_db=12.34, min_gap=0.0012345, window=200, min_duration=0.004
    )


def test_unreadable_annotations_keep_the_settings_as_they_are(app, wav):
    file = file_of(wav)
    file.write_text("not json", encoding="utf-8")
    window = LabBrowserWindow(wav)
    assert not window.tools.form.isEnabled()
    assert not window.tools.set_own(SnapSettings(threshold_db=20))
    assert window.tools.settings == SnapSettings()
    assert file.read_text(encoding="utf-8") == "not json"
    window.close()


def test_settings_for_one_box_leave_the_recording_alone(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    assert not form.only_box.isEnabled()  # no box yet
    draw(view, 0.58, 0.74, 4000, 6000)
    assert form.only_box.isEnabled() and not form.only_box.isChecked()
    form.only_box.setChecked(True)
    form.min_gap.setValue(50)
    form.dip_db.setValue(6)
    box_only = SnapSettings(min_gap=0.05, dip_db=6)
    assert annotator.pending.settings == box_only == annotator.pending.estimate.settings
    assert "this box" in form.whose.text() and not form.use_defaults.isEnabled()
    assert "settings of this box" in panel.status.text()
    # The recording has none of its own, and nothing is written for it.
    assert window.tools.own is None and not file_of(wav).exists()
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotation_file(file_of(wav))
    assert snap_settings(parts) is None and len(parts.annotations) == len(TRILL)
    assert all(boundary_info(p).settings == box_only for p in parts.annotations)
    # The next box has the recording's settings again.
    assert not form.only_box.isChecked() and form.dip_db.text() == "Off"
    draw(view, 0.27, 0.37, 3000, 5000)
    assert annotator.pending.estimate.settings == SnapSettings()


def test_unticking_one_box_looks_with_the_recordings_again(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    draw(view, 0.27, 0.37, 3000, 5000)
    form.only_box.setChecked(True)
    form.threshold_db.setValue(30)
    assert annotator.pending.estimate.settings == SnapSettings(threshold_db=30)
    form.only_box.setChecked(False)
    assert annotator.pending.settings is None
    assert annotator.pending.estimate.settings == SnapSettings()
    assert form.threshold_db.value() == 12


def test_the_background_is_said_with_the_edges(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    draw(view, 0.27, 0.37, 3000, 5000)
    assert "margins of the box" in form.background.text()
    assert "background" not in panel.status.text()  # the usual: not said
    key(view, Qt.Key.Key_Escape)
    annotator.set_level("noise")
    draw(view, 0.05, 0.15, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    annotator.set_level("syllable")
    draw(view, 0.27, 0.37, 3000, 5000)
    said = "the noise marked at 0.05–0.15 s"
    assert said in form.background.text()
    assert f"background from {said}" in panel.status.text()


def test_an_annotation_is_looked_in_again(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    # Kept with edges dragged by hand, too late and too early.
    draw(view, 0.27, 0.37, 3000, 5000)
    view.select(0.31 * RATE, 0.33 * RATE, 3000, 5000)
    key(view, Qt.Key.Key_A)
    key(view, Qt.Key.Key_W, SHIFT)
    key(view, Qt.Key.Key_Return)
    (kept,) = read_annotations(file_of(wav))
    assert (
        boundary_info(kept).method == "manual" and boundary_info(kept).settings is None
    )
    panel.edit_annotation(0, "A", "a note")
    kept = read_annotations(file_of(wav))[0]

    key(view, Qt.Key.Key_Return, SHIFT)  # it is chosen
    pending = annotator.pending
    assert pending is not None and pending.replaces == kept.id
    assert annotator.chosen is None
    # Found as it is in the sound, and not the neighbour the room takes in.
    assert near(view.selection.start, 0.30) and near(view.selection.stop, 0.34)
    # The settings can be changed, and it is looked in again.
    form.threshold_db.setValue(15)
    assert pending.estimate.settings == SnapSettings(threshold_db=15)
    key(view, Qt.Key.Key_Return)
    (again,) = read_annotations(file_of(wav))
    assert (again.id, again.label, again.flags, again.note) == (
        kept.id,
        "A",
        frozenset({"other-bird?"}),
        "a note",
    )
    assert boundary_info(again).method == "snap" and boundary_info(
        again
    ).settings == SnapSettings(threshold_db=15)
    assert near(again.start, 0.30) and near(again.stop, 0.34)
    assert "found again" in panel.status.text()
    # One change, to be undone as one.
    assert (
        panel.undo()
        and boundary_info(read_annotations(file_of(wav))[0]).method == "manual"
    )


def test_looking_again_is_let_go_of_with_esc(window, wav):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    draw(view, 0.27, 0.37, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    before = read_annotations(file_of(wav))
    key(view, Qt.Key.Key_Return, SHIFT)
    assert annotator.pending is not None
    key(view, Qt.Key.Key_Escape)
    assert annotator.pending is None and read_annotations(file_of(wav)) == before
    # Nothing chosen: nothing to look in again.
    key(view, Qt.Key.Key_Return, SHIFT)
    assert annotator.pending is None and "Choose an annotation" in panel.status.text()


def test_an_annotation_looked_in_again_can_be_split(window, wav, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from soundlab import _corrections

    panel = window.panel
    view, form = panel.view, window.tools.form
    form.min_gap.setValue(50)  # the trill is kept as one
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_D)
    key(view, Qt.Key.Key_Return)
    assert len(read_annotations(file_of(wav))) == 1
    key(view, Qt.Key.Key_Return, SHIFT)
    form.only_box.setChecked(True)
    form.dip_db.setValue(6)
    (source,) = panel.annotations
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Cancel
    )
    key(view, Qt.Key.Key_R, CONTROL)
    assert panel.annotations == [source]
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes
    )
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotations(file_of(wav))  # in place of the one
    assert len(parts) == len(TRILL) and all(not p.label for p in parts)
    for part in parts:
        assert boundary_info(part).method == "split"
        assert _corrections.derivation(part)["history"][source.id]["label"] == "D"
    assert panel.undo() and panel.annotations == [source]


def test_looking_again_takes_no_neighbour_into_an_annotation(window, wav):
    panel = window.panel
    view = panel.view
    start, stop, _ = TRILL[1]
    draw(view, start - 0.005, stop + 0.005, 4000, 6000)
    key(view, Qt.Key.Key_Return)
    key(view, Qt.Key.Key_Return, SHIFT)
    rough = view.rough
    # The room around it takes in the elements before and after it ...
    assert rough.start < TRILL[0][1] * RATE and rough.stop > TRILL[2][0] * RATE
    # ... but only it is found.
    assert near(view.selection.start, start) and near(view.selection.stop, stop)


def test_the_background_is_kept_with_each_annotation(window, wav):
    from soundlab import Box, find_again, floor_of, snap

    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    draw(view, 0.27, 0.37, 2600, 5400)
    key(view, Qt.Key.Key_Return)
    (kept,) = read_annotations(file_of(wav))
    assert (
        boundary_info(kept).background.method == "margins"
        and boundary_info(kept).background.level_db is not None
    )

    # Against noise marked: its level, and which noise it was.
    annotator.set_level("noise")
    draw(view, 0.05, 0.15, 2400, 5600)
    key(view, Qt.Key.Key_Return)
    noise = next(a for a in read_annotations(file_of(wav)) if a.level == "noise")
    assert boundary_info(noise).background is None  # kept as drawn
    annotator.set_level("syllable")
    draw(view, 0.27, 0.37, 3000, 5000)
    # Use this drawing's pixel-rounded band, independent of the earlier boxes.
    rough = annotator.pending.rough
    key(view, Qt.Key.Key_Return)
    second = [a for a in read_annotations(file_of(wav)) if a.level == "syllable"]
    measured = next(
        a for a in second if boundary_info(a).background.method != "margins"
    )
    assert boundary_info(measured).background.annotation_id == noise.id
    with panel.source.open() as sound:
        box = Annotation.of(
            sound, rough.start, rough.stop, rough.low, rough.high, channel=1
        )
        stretch = Annotation(noise.start, noise.stop, box.low, box.high, 1)
        assert boundary_info(measured).background.region == Box.of(stretch)
        assert boundary_info(measured).background.level_db == floor_of(
            sound, stretch, boundary_info(measured).settings
        )
        # With the noise gone, the level kept still finds the same edges.
        panel.remove_annotation(panel.annotations.index(noise))
        again = snap(
            sound,
            box,
            boundary_info(measured).settings,
            floor_db=boundary_info(measured).background.level_db,
        )
    assert (again.start, again.stop) == (measured.start, measured.stop)

    # The correction keeps the automatic estimate and its background.
    annotator.choose(panel.annotations.index(measured))
    x, y = round(view._x_of(view.selection.stop)), round(view._y_of(4000))
    QTest.mousePress(view, Qt.MouseButton.LeftButton, NONE, QPoint(x, y))
    QTest.mouseMove(view, QPoint(x + 15, y))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, NONE, QPoint(x + 15, y))
    moved = panel.annotations[annotator.chosen]
    assert (
        boundary_info(moved).method == "manual"
        and boundary_info(moved).background is None
    )
    assert boundary_info(moved).previous == boundary_info(measured)
    with panel.source.open() as sound:
        assert find_again(sound, moved) == again


def test_split_parts_keep_the_background(window, wav):
    panel = window.panel
    view = panel.view
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotations(file_of(wav))
    assert len(parts) == len(TRILL)
    assert (
        len({boundary_info(p).background.level_db for p in parts}) == 1
    )  # one box, one background
    assert all(
        boundary_info(p).background.method == "margins"
        and boundary_info(p).background.level_db is not None
        for p in parts
    )


def test_every_annotation_is_found_again_from_what_it_keeps(window, wav):
    from soundlab import find_again

    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    # Against noise marked, which is taken away after: the nearest is the
    # background of every box.
    annotator.set_level("noise")
    draw(view, 0.05, 0.15, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    annotator.set_level("syllable")
    draw(view, 0.27, 0.37, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    # Snapped, with settings of the recording.
    form.threshold_db.setValue(15)
    draw(view, 0.37, 0.46, 3000, 5000)
    key(view, Qt.Key.Key_Return)
    # Split, with settings of the box.
    draw(view, 0.58, 0.74, 4000, 6000)
    form.only_box.setChecked(True)
    form.dip_db.setValue(6)
    key(view, Qt.Key.Key_R, CONTROL)
    # Looked in again: its room takes in the elements beside it.
    (third,) = [a for a in panel.annotations if near(a.start, TRILL[2][0])]
    annotator.choose(panel.annotations.index(third))
    key(view, Qt.Key.Key_Return, SHIFT)
    key(view, Qt.Key.Key_Return)
    noise = next(a for a in panel.annotations if a.level == "noise")
    panel.remove_annotation(panel.annotations.index(noise))

    kept = read_annotations(file_of(wav))
    assert len(kept) == 2 + len(TRILL)
    # All were found against the noise that has gone.
    assert all(boundary_info(a).background.annotation_id == noise.id for a in kept)
    with panel.source.open() as sound:
        for annotation in kept:
            assert boundary_info(annotation).rough is not None
            again = find_again(sound, annotation)
            assert (again.start, again.stop) == (annotation.start, annotation.stop)


def test_where_a_box_would_be_split_is_shown_as_settings_change(window, wav):
    panel = window.panel
    view, annotator, form = panel.view, window.tools.annotator, window.tools.form
    draw(view, 0.58, 0.74, 4000, 6000)
    annotator.refresh_preview()  # else a moment later
    assert len(view.preview) == len(TRILL) and view.preview_channel == 1
    for part, (start, stop, _) in zip(view.preview, TRILL, strict=True):
        assert near(part.start, start) and near(part.stop, stop)
    assert f"Ctrl+R would make {len(TRILL)}" in panel.status.text()
    # Gaps longer than the trill's: one sound, nothing to show.
    form.min_gap.setValue(50)
    annotator.refresh_preview()
    assert view.preview == () and "Ctrl+R would make" not in panel.status.text()
    form.dip_db.setValue(6)
    annotator.refresh_preview()
    assert len(view.preview) == len(TRILL)
    # Ctrl+R makes what was shown.
    shown = [(p.start, p.stop) for p in view.preview]
    key(view, Qt.Key.Key_R, CONTROL)
    parts = read_annotations(file_of(wav))
    assert [(p.start, p.stop) for p in parts] == shown
    annotator.refresh_preview()
    assert view.preview == ()  # nothing chosen to split


def test_the_split_preview_waits_for_changes_to_stop(window):
    panel = window.panel
    view = panel.view
    draw(view, 0.58, 0.74, 4000, 6000)
    QTest.qWait(100)
    assert len(view.preview) == len(TRILL)
    window.tools.form.min_gap.setValue(50)
    assert len(view.preview) == len(TRILL)  # not yet
    QTest.qWait(100)
    assert view.preview == ()


def test_a_single_sound_has_no_split_preview(window):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    draw(view, 0.27, 0.37, 3000, 5000)
    annotator.refresh_preview()
    assert view.preview == () and annotator.preview == []


def test_review_from_selected_song_uses_marked_noise(window):
    panel = window.panel
    view, annotator = panel.view, window.tools.annotator
    annotator.set_level("noise")  # the background of the tight box of the song
    draw(view, 0.05, 0.15, 3000, 7000)
    key(view, Qt.Key.Key_Return)
    # A legacy song without a saved reference or snapping history.
    assert panel.store_annotations([*panel.annotations, review_song()])
    annotator.choose(1)
    key(view, Qt.Key.Key_2, CONTROL)
    assert window.tools.review.song_id == panel.annotations[1].id
    assert len(view.preview) == len(TRILL)
    assert "noise marked" in window.tools.review.background
    window.tools.review.discard()
    assert view.preview == ()
    window.tools.review.preview()
    assert len(view.preview) == len(TRILL)
    song = panel.annotations[1]
    assert annotator.split()
    assert song in panel.annotations
    parts = [a for a in panel.annotations if a.level == "syllable"]
    assert len(parts) == len(TRILL)
    assert all(a.parent == song.id for a in parts)
    annotator.cancel()
    annotator.refresh_preview()
    assert view.preview == ()


def test_points_survive_interval_editing(window, wav):
    panel = window.panel
    annotator = window.tools.annotator
    marker = Annotation(round(0.30 * RATE), level="syllable", label="P")
    noise = Annotation(0, level="noise")
    assert panel.store_annotations([noise, marker])
    draw(panel.view, 0.27, 0.37, 3000, 5000)
    assert annotator.accept()
    saved = read_annotations(file_of(wav))
    assert marker in saved and noise in saved
    interval = next(a for a in saved if a.stop is not None)
    assert boundary_info(interval).background.method == "margins"
    annotator.choose(panel.annotations.index(marker))
    assert panel.view.selection is None
    assert not annotator.reopen()
    assert not annotator.split()
    assert not annotator.accept_and_next()
    annotator.refresh_preview()
    assert not annotator.preview


def test_unknown_boundary_version_protects_the_file(app, wav):
    path = file_of(wav)
    item = Annotation(0, 20, extensions={"soundlab": {"version": 2}})
    AnnotationFile((item,)).write(path)
    original = path.read_bytes()
    window = LabBrowserWindow(wav)
    assert "unsupported soundlab extension version" in window.panel.annotations_error
    assert not window.tools.set_own(SnapSettings())
    assert path.read_bytes() == original
    window.close()


def test_defaults_preserve_other_extensions_and_metadata(app, wav):
    path = file_of(wav)
    document = AnnotationFile(
        usermetadata={"site": "A"},
        extensions={"soundlab": {"version": 1, "extra": 42}, "other": {"value": True}},
    )
    document.write(path)
    window = LabBrowserWindow(wav)
    assert window.tools.set_own(SnapSettings())
    assert window.tools.set_own(None)
    assert read_annotation_file(path) == document
    window.close()


def test_background_error_is_not_treated_as_short_noise(window, monkeypatch):
    panel = window.panel
    annotator = window.tools.annotator
    assert panel.store_annotations([Annotation(0, 1000, level="noise")])

    def fail(*args):
        raise ValueError("invalid noise data")

    monkeypatch.setattr("soundlab._review._background", fail)
    draw(panel.view, 0.27, 0.37, 3000, 5000)
    assert "invalid noise data" in annotator.message
    assert annotator.pending.estimate is None


def review_song(start=0.56, stop=0.76, channel=1):
    return Annotation(
        round(start * RATE),
        round(stop * RATE),
        4000 / RATE,
        6000 / RATE,
        channel,
        level="song",
        label="S",
        flags={"focal"},
        note="field",
        annotator="original",
    )


def test_review_overlap_preview_apply_and_undo(window, wav, app):
    from soundlab import _review

    panel, tools = window.panel, window.tools
    editor, review = tools.annotator, tools.review
    song, other = review_song(), review_song(0.59, 0.72)
    assert panel.store_annotations([song, other])
    before = file_of(wav).read_bytes()
    view = panel.view
    old = (view.start, view.stop, view.low, view.high)
    editor.annotator = "assistant"
    editor.choose(0)
    review.action.trigger()
    app.processEvents()
    assert review.song == song and review.bar.isVisible()
    assert len(review.parts) == len(view.preview) == len(TRILL)
    assert not review.mark.isEnabled()
    tools.form.min_gap.setValue(50)
    assert not review.apply() and not view.preview
    review.preview()
    assert len(review.parts) == len(view.preview) == 1
    assert tools.own is None and file_of(wav).read_bytes() == before
    review.discard()
    assert not view.preview and review.settings == tools.settings
    review.preview()
    proposed = review.parts.copy()
    assert review.apply() and not review.apply()
    assert not view.preview
    assert _review.children(song, panel.annotations) == proposed
    for part in proposed:
        assert part.parent == song.id and part.annotator == "assistant"
        assert not part.label and not part.flags and not part.note
        assert (part.low, part.high) == (song.low, song.high)
        assert boundary_info(part).method == "split"
    assert panel.undo() and panel.annotations == [song, other]
    assert panel.redo()
    review.preview()
    assert not review.apply_button.isEnabled() and not review.apply()
    assert review.decide("reviewed")
    assert "Reviewed" in review.summary.text()
    assert editor.step(1) and panel.annotations[editor.chosen] == proposed[0]
    editor.set_label("A")
    assert "Reviewed" in review.summary.text()
    assert editor.remove()
    assert "Needs review" in review.summary.text()
    assert panel.undo()
    assert "Reviewed" in review.summary.text()
    review.step(1)
    assert review.song == other
    review.close()
    assert (view.start, view.stop, view.low, view.high) == pytest.approx(old)
    assert not view.preview and not review.song_id
    editor.choose(0)
    editor.set_level("syllable")
    assert not editor.split()
    assert len(panel.annotations) == len(TRILL) + 2


def test_review_all_channels_and_exclusion(window, wav, monkeypatch):
    panel = window.panel
    review = window.tools.review
    song = review_song(channel=None)
    assert panel.store_annotations([song])
    review.open(song.id)
    assert not review.parts and "channel" in review.details.text()
    review.channel.setCurrentIndex(2)
    assert len(review.parts) == len(TRILL)
    with monkeypatch.context() as m:
        m.setattr(panel, "_save_document", lambda **kwargs: False)
        assert not review.apply()
        assert panel.annotations == [song] and review.apply_button.isEnabled()
    assert review.decide("excluded", "another bird")
    assert (
        "Excluded" in review.summary.text() and "another bird" in review.details.text()
    )
    review.preview()
    assert not review.apply()
    assert review.decide("reopen")
    review.preview()
    assert review.apply()
    assert all(a.channel == 1 for a in panel.annotations if a.parent)
    panel.variant = "second"
    panel._load_annotations()
    assert not review.song_id and not review.apply()
    assert not panel.annotations


def test_review_zero_results_and_failed_read(window, monkeypatch):
    panel, tools = window.panel, window.tools
    song = review_song(0.02, 0.13)
    assert panel.store_annotations([song])
    review = tools.review
    review.open(song.id)
    assert "0 proposed" in review.summary.text() and not review.apply()

    def fail(*args):
        raise ValueError("unavailable samples")

    monkeypatch.setattr("soundlab._review.propose", fail)
    review.preview()
    assert "unavailable samples" in review.details.text() and not review.apply()
    assert panel.undo() and not review.song_id


def test_review_insert_uses_explicit_parent_and_defaults(window):
    panel, tools = window.panel, window.tools
    song, other = review_song(0.2, 0.55), review_song(0.25, 0.5)
    assert panel.store_annotations([song, other])
    review = tools.review
    review.open(song.id)
    tools.form.threshold_db.setValue(16)
    review.defaults.click()
    assert tools.own == SnapSettings(threshold_db=16)
    draw(panel.view, 0.27, 0.37, 4000, 5800)
    tools.form.threshold_db.setValue(19)
    assert tools.annotator.pending.settings == SnapSettings(threshold_db=19)
    assert not review.preview_button.isEnabled()
    assert tools.annotator.accept()
    assert next(a for a in panel.annotations if a.level == "syllable").parent == song.id
    assert panel.undo()
    assert snap_settings(panel.annotation_document) == tools.own
    review.preview()
    key(panel.view, Qt.Key.Key_Escape)
    assert review.song_id and not panel.view.preview
    key(panel.view, Qt.Key.Key_Escape)
    assert not review.song_id


def test_review_context_action_and_source_switch(window, wav):
    from PySide6.QtWidgets import QMenu

    panel = window.panel
    editor, review = window.tools.annotator, window.tools.review
    editor.set_active(False)
    song = review_song()
    assert panel.store_annotations([song])
    menu = QMenu(panel)
    panel.annotation_menu.emit(menu, 0)
    menu.actions()[0].trigger()
    assert review.song == song and editor.active
    assert review.parts
    review.edit(SnapSettings(dip_db=12))
    assert panel.open(wav)
    QTest.qWait(90)
    assert not review.song_id and not editor.active and not panel.view.preview
    assert not review.apply() and panel.annotations == [song]


def test_review_protects_excluded_children(window):
    panel = window.panel
    editor, review = window.tools.annotator, window.tools.review
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    assert review.apply() and review.decide("excluded", "echo")
    assert not panel.remove_annotation(1)
    review.close()
    editor.choose(1)
    assert not editor.remove() and not editor.reopen()
    assert not panel.edit_annotation(1, "X", "")
    review.open(song.id)
    assert review.decide("reopen")
    assert panel.remove_annotation(1)


def test_invalid_song_review_refuses_writes(app, wav):
    from dataclasses import replace

    song = replace(
        review_song(),
        extensions={
            "soundlab": {"version": 1, "segmentation_review": {"future": True}}
        },
    )
    path = file_of(wav)
    AnnotationFile((song,)).write(path)
    original = path.read_bytes()
    window = LabBrowserWindow(wav)
    assert window.panel.annotations_error
    assert not window.panel.store_annotations([])
    assert path.read_bytes() == original
    window.close()


def test_song_first_then_review_with_original_margins(window, wav):
    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    editor.set_active(False)
    editor.set_active(True)
    assert editor.level == "song"
    tools.form.policy.setCurrentText("Automatic margins")
    tools.form.threshold_db.setValue(15)
    draw(view, 0.58, 0.74, 4000, 6000)
    editor.refresh_preview()
    assert view.rough and not view.preview
    key(view, Qt.Key.Key_2, CONTROL)
    assert editor.pending and editor.level == "song" and not view.preview
    key(view, Qt.Key.Key_Return)
    editor.refresh_preview()
    assert not view.preview and not review.song_id
    (song,) = panel.annotations
    info = boundary_info(song)
    assert info.rough.start < song.start < song.stop < info.rough.stop
    key(view, Qt.Key.Key_2, CONTROL)
    assert review.song == song and len(view.preview) == len(TRILL)
    child = boundary_info(review.parts[0])
    assert (child.rough.start, child.rough.stop) == (song.start, song.stop)
    assert child.background.method == "song_margins"
    assert child.background.region == info.rough
    assert child.background.level_db == info.background.level_db
    assert review.settings == SnapSettings()
    tools.form.threshold_db.setValue(17)
    review.defaults.click()
    review.close()
    assert editor.level == "song" and not view.preview
    panel.open(wav)
    assert tools.own == SnapSettings(threshold_db=15)
    assert snap_settings(panel.annotation_document) == SnapSettings(threshold_db=17)


def test_temporary_noise_during_review(window):
    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    tools.form.threshold_db.setValue(15)
    review.preview()
    for accept in (False, True):
        key(view, Qt.Key.Key_3, CONTROL)
        assert not view.preview and not tools.form.isEnabled()
        view.set_view(0, RATE)
        draw(view, 0.05, 0.15, 4100, 5900)
        key(view, Qt.Key.Key_Return if accept else Qt.Key.Key_Escape)
        assert review.song.id == song.id and editor.level == "syllable"
        assert tools.form.isEnabled() and review.settings.threshold_db == 15
        assert len(review.parts) == len(TRILL)
        bg = boundary_info(review.parts[0]).background
        if accept:
            assert len(panel.annotations) == 1
            assert bg.method == "reference" and near(bg.region.start, 0.05)
            assert panel.undo() and panel.annotations == [song]
        else:
            assert bg.method == "outside" and panel.annotations == [song]


def test_explicit_song_reference_reuse_replace_and_reopen(window, wav):
    from soundlab import _review

    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    editor.set_level("song")
    draw(view, 0.27, 0.37, 3000, 5000)
    assert editor.pending.waiting and editor.pending.estimate is None
    assert not editor.accept() and not file_of(wav).exists()
    rough = view.selection
    draw(view, 0.04, 0.14, 1000, 1000)
    assert view.reference_channel == 1
    assert (view.reference.low, view.reference.high) == (rough.low, rough.high)
    assert near(view.selection.start, 0.30)
    assert editor.accept()
    (first,) = panel.annotations
    ref = _review.reference(first)
    assert boundary_info(first).background.region == ref
    draw(view, 0.58, 0.74, 4000, 6000)
    key(view, Qt.Key.Key_3, CONTROL | SHIFT)
    assert editor.accept()
    first, song = panel.annotations
    copied = _review.reference(song)
    assert copied.start == ref.start and copied.low != ref.low
    # A nearer standalone noise annotation must not replace the song reference.
    noise = Annotation(25000, 26500, channel=1, level="noise")
    assert panel.store_annotations([first, noise, song])
    panel.open(wav)
    editor.choose(2)
    editor.set_level("syllable")
    assert len(review.parts) == len(TRILL)
    assert boundary_info(review.parts[0]).background == boundary_info(song).background
    assert review.apply()
    saved = _review.children(song, panel.annotations)
    key(view, Qt.Key.Key_3, CONTROL)
    view.set_view(0, RATE)
    draw(view, 0.8, 0.9, 5000, 5000)
    key(view, Qt.Key.Key_Return)
    assert near(_review.reference(review.song).start, 0.8)
    assert _review.children(song, panel.annotations) == saved
    assert _review.reference(panel.annotations[0]) == ref
    assert boundary_info(review.song) == boundary_info(song)
    assert panel.undo() and review.song == song


def test_reference_must_fit_and_not_overlap_accepted_song(window):
    panel = window.panel
    editor, view = window.tools.annotator, panel.view
    editor.set_level("song")
    draw(view, 0.55, 0.75, 4000, 6000)
    editor._reference_made(0, 100)
    assert "full window" in editor.message and not editor.accept()
    draw(view, 0.60, 0.68, 5000, 5000)
    assert not editor.accept() and "overlap" in editor.message
    key(view, Qt.Key.Key_3, CONTROL)
    draw(view, 0.56, 0.58, 5000, 5000)
    assert editor.accept()
    (song,) = panel.annotations
    key(view, Qt.Key.Key_3, CONTROL)
    draw(view, 0.61, 0.69, 5000, 5000)
    assert "overlap" in editor.message and not editor.accept()
    key(view, Qt.Key.Key_Escape)
    assert panel.annotations == [song] and not editor.edit_reference


def test_unfinished_reference_does_not_follow_recording(window, wav):
    panel = window.panel
    editor, view = window.tools.annotator, panel.view
    editor.set_level("song")
    draw(view, 0.58, 0.74, 4000, 6000)
    assert editor.pending.waiting
    panel.open(wav)
    assert editor.pending is None and view.reference is None
    draw(view, 0.58, 0.74, 4000, 6000)
    assert editor.pending.waiting
    draw(view, 0.04, 0.14, 1000, 1000)
    assert editor.accept()
    original = file_of(wav).read_bytes()
    key(view, Qt.Key.Key_3, CONTROL)
    draw(view, 0.80, 0.91, 5000, 5000)
    assert editor.draft
    panel.open(wav)
    assert not editor.edit_reference and editor.draft is None
    assert not editor.accept() and file_of(wav).read_bytes() == original


def test_manual_song_and_reopened_song_keep_reference(window):
    from soundlab import _review

    panel = window.panel
    editor, view = window.tools.annotator, panel.view
    editor.set_level("song")
    draw(view, 0.58, 0.74, 4000, 6000)
    draw(view, 0.04, 0.14, 1000, 1000)
    view.select(0.59 * RATE, 0.72 * RATE, 4000, 6000)
    view.selection_made.emit(False)
    assert editor.accept()
    (song,) = panel.annotations
    assert boundary_info(song).method == "manual"
    region = _review.reference(song)
    assert region is not None
    assert editor.reopen()
    assert editor.pending.estimate.background.region == region
    assert editor.accept()
    assert _review.reference(panel.annotations[0]) == region


def test_review_bracket_shortcuts(window, monkeypatch):
    """Only Ctrl+bracket merges. Plain and shifted brackets navigate."""
    panel = window.panel
    editor, review = window.tools.annotator, window.tools.review
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    calls = []
    monkeypatch.setattr(editor, "step", lambda d: calls.append(("step", d)))
    monkeypatch.setattr(review, "merge_selected", lambda d: calls.append(("merge", d)))
    for bracket, direction in [
        (Qt.Key.Key_BracketLeft, -1),
        (Qt.Key.Key_BracketRight, 1),
    ]:
        for modifiers, action in [(CONTROL, "merge"), (NONE, "step"), (SHIFT, "step")]:
            calls.clear()
            key(panel.view, bracket, modifiers)
            assert calls == [(action, direction)], (bracket, modifiers, calls)


def test_review_manual_menu_split_and_keyboard_merge(window, wav, monkeypatch):
    from PySide6.QtWidgets import QMenu

    from soundlab import _corrections, _review

    panel = window.panel
    editor, review = window.tools.annotator, window.tools.review
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    assert review.apply() and review.decide("reviewed")
    song = review.song
    before = panel.annotations
    first = _review.children(song, before)[0]
    frame = first.start + 17
    menu = QMenu()
    menu.setProperty("frame", frame)
    panel.annotation_menu.emit(menu, before.index(first))
    split, previous, following = menu.actions()[:3]
    assert split.isEnabled() and not previous.isEnabled() and following.isEnabled()
    editor.annotator = "new"
    split.trigger()
    assert "Needs review" in review.summary.text()
    assert not review.parts
    after = panel.annotations
    left, right, *others = _review.children(song, after)
    assert left.stop == right.start == frame
    assert left.start == first.start and right.stop == first.stop
    assert left.annotator == right.annotator == "new"
    assert after[editor.chosen] == right
    assert (
        _corrections.derivation(left)["history"][first.id]["extensions"]
        == first.extensions
    )
    assert (
        panel.undo()
        and panel.annotations == before
        and "Reviewed" in review.summary.text()
    )
    assert panel.redo() and panel.annotations == after
    editor.choose(after.index(right))
    assert editor.chosen == after.index(right)
    key(panel.view, Qt.Key.Key_BracketLeft, CONTROL)
    assert editor.message == "Merged syllables"
    merged, *remaining = _review.children(song, panel.annotations)
    assert merged.start == first.start and merged.stop == first.stop
    assert merged.id != first.id and remaining == others
    assert _corrections.derivation(merged)["sources"] == [left.id, right.id]
    assert panel.undo() and panel.annotations == after
    # Failed writes must leave the document and undo history in place.
    with monkeypatch.context() as m:
        m.setattr(panel, "store_annotations", lambda *args: False)
        assert not review.correct(left, 1)
    assert panel.annotations == after and panel.undo() and panel.annotations == before
    panel.open(wav)
    assert panel.annotations == before


def test_correction_metadata_confirmation_and_protection(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    panel, review = window.panel, window.tools.review
    song = review_song()
    a = Annotation(
        28000,
        29000,
        parent=song.id,
        level="syllable",
        label="A",
        note="first",
        channel=1,
    )
    b = Annotation(30000, 31000, parent=song.id, level="syllable", label="B", channel=1)
    marker = Annotation(28001, parent=a.id)
    assert panel.store_annotations([song, a, marker, b])
    review.open(song.id)
    assert not review.correct(a, 1)
    assert not review.correct(a, 0, 28500)
    assert panel.store_annotations([song, a, b])
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Cancel
    )
    assert not review.correct(a, 1) and panel.annotations == [song, a, b]
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes
    )
    assert review.correct(a, 1)
    song, merged = panel.annotations
    assert merged.start == a.start and merged.stop == b.stop and not merged.label
    assert review.decide("excluded", "echo")
    assert not review.correct(merged, 0, 30000)


def test_review_split_at_pointer(window, monkeypatch, app):
    from PySide6.QtGui import QCursor

    panel, review = window.panel, window.tools.review
    song = review_song()
    # The only syllable can have exactly the same footprint as its song.
    a = Annotation(
        song.start,
        song.stop,
        song.low,
        song.high,
        parent=song.id,
        level="syllable",
        channel=1,
    )
    assert panel.store_annotations([song, a])
    review.open(song.id)
    app.processEvents()
    view = panel.view
    pos = point(view, 0.63, 5000)
    monkeypatch.setattr(QCursor, "pos", lambda: view.mapToGlobal(pos))
    key(view, Qt.Key.Key_K, CONTROL)
    left, right = [a for a in panel.annotations if a.parent == song.id]
    assert left.stop == right.start == round(view.frame_at(pos.x()))
    assert not view.preview
    window.tools.annotator.choose(panel.annotations.index(left))
    assert window.tools.annotator.chosen == panel.annotations.index(left)
    key(view, Qt.Key.Key_BracketRight, CONTROL)
    assert window.tools.annotator.message == "Merged syllables"
    assert len(panel.annotations) == 2


def test_review_exact_manual_drag_bypasses_analysis(window, monkeypatch):
    import math

    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    assert review.parts

    def unexpected(*args, **kwargs):
        pytest.fail("Manual insertion must bypass edge estimation")

    monkeypatch.setattr("soundlab._annotating.snap", unexpected)
    monkeypatch.setattr("soundlab._review.song_background", unexpected)
    start, stop = point(view, 0.590, 5300), point(view, 0.615, 5300)
    QTest.mousePress(view, Qt.MouseButton.LeftButton, SHIFT | CONTROL, start)
    QTest.mouseMove(view, stop)
    assert (view.selection.low, view.selection.high) == (4000, 6000)
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, SHIFT | CONTROL, stop)
    assert not view.preview and not view.rough and not tools.form.isEnabled()
    assert editor.pending.manual and not editor.split()
    assert editor.accept()
    assert tools.form.isEnabled()
    original, child = panel.annotations
    assert (
        original == song and child.parent == song.id and child.channel == song.channel
    )
    assert (child.start, child.stop) == (
        math.floor(view.frame_at(start.x())),
        math.ceil(view.frame_at(stop.x())),
    )
    assert (child.low, child.high) == (song.low, song.high)
    assert (
        boundary_info(child).method == "manual"
        and boundary_info(child).previous is None
    )
    assert panel.undo() and panel.annotations == [song]
    review.close()
    assert view.selection_band is None


def test_review_band_actions_preserve_time_identity_and_estimate(window, monkeypatch):
    from PySide6.QtWidgets import QDialog, QDialogButtonBox, QDoubleSpinBox, QMenu

    panel, review = window.panel, window.tools.review
    song = review_song()
    assert panel.store_annotations([song])
    review.open(song.id)
    assert review.apply()
    original, *siblings = panel.annotations[1:]

    def trigger(text):
        menu = QMenu()
        panel.annotation_menu.emit(menu, 1)
        action = next(a for a in menu.actions() if a.text().startswith(text))
        assert action.isEnabled()
        action.trigger()

    def edit(dialog):
        low, high = dialog.findChildren(QDoubleSpinBox)
        ok = dialog.findChild(QDialogButtonBox).button(
            QDialogButtonBox.StandardButton.Ok
        )
        low.setValue(6000)
        assert not ok.isEnabled()
        low.setValue(4750)
        high.setValue(5250)
        assert ok.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", edit)
    trigger("Adjust band")
    changed = panel.annotations[1]
    assert (changed.low, changed.high) == (4750 / RATE, 5250 / RATE)
    assert (changed.id, changed.start, changed.stop) == (
        original.id,
        original.start,
        original.stop,
    )
    assert boundary_info(changed).previous == boundary_info(original)
    assert panel.annotations == [song, changed, *siblings]
    trigger("Use song band")
    restored = panel.annotations[1]
    assert (restored.low, restored.high) == (song.low, song.high)
    assert boundary_info(restored).previous == boundary_info(original)
    assert panel.undo() and panel.annotations[1] == changed
    assert panel.undo() and panel.annotations[1] == original


def test_single_syllable_recalculation_uses_local_settings_and_song_reference(window):
    from PySide6.QtWidgets import QMenu

    from soundlab import Box, _review

    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    song = _review.with_reference(review_song(0.59, 0.74), Box(1000, 5000))
    child = Annotation(
        round(0.597 * RATE),
        round(0.613 * RATE),
        4500 / RATE,
        5500 / RATE,
        1,
        label="A",
        note="original",
        flags={"buzz"},
        level="syllable",
        parent=song.id,
        annotator="HB",
    )
    assert panel.store_annotations([song, child])
    review.open(song.id)
    review.edit(SnapSettings(threshold_db=18))
    menu = QMenu()
    panel.annotation_menu.emit(menu, 1)
    next(a for a in menu.actions() if a.text().startswith("Recalculate")).trigger()
    estimate = editor.pending.estimate
    assert estimate.settings.threshold_db == 18 and estimate.rough.start == song.start
    assert (
        estimate.background.region.start == 1000
        and estimate.background.region.low == child.low
    )
    assert not view.preview and panel.annotations == [song, child]
    key(view, Qt.Key.Key_Escape)
    assert not editor.pending and panel.annotations == [song, child]
    editor.choose(1)
    key(view, Qt.Key.Key_Return, SHIFT)
    assert editor.accept()
    saved, part = panel.annotations
    assert saved == song and part.id == child.id and part.parent == song.id
    assert (part.label, part.note, part.flags, part.annotator) == (
        "A",
        "original",
        child.flags,
        "HB",
    )
    assert boundary_info(part) == estimate
    assert near(part.start, 0.60) and near(part.stop, 0.61)
    assert panel.undo() and panel.annotations == [song, child]


def test_review_no_overlap_or_failed_recalculation_cannot_replace_child(
    window, monkeypatch
):
    panel, tools = window.panel, window.tools
    song = review_song()
    child = Annotation(
        27000, 27600, song.low, song.high, 1, level="syllable", parent=song.id
    )
    assert panel.store_annotations([song, child])
    tools.review.open(song.id)
    assert tools.review.recalculate(child)
    assert "No overlapping" in tools.annotator.message
    assert not tools.annotator.accept()

    def fail(*args):
        raise ValueError("unavailable samples")

    monkeypatch.setattr("soundlab._review.song_background", fail)
    tools.form.threshold_db.setValue(20)
    assert "unavailable samples" in tools.annotator.message
    assert not tools.annotator.accept()
    assert panel.annotations == [song, child]


def test_review_snapped_insert_uses_song_band_and_outside_reference(window):
    panel, tools = window.panel, window.tools
    song = review_song()
    assert panel.store_annotations([song])
    review = tools.review
    review.open(song.id)
    review.edit(SnapSettings(threshold_db=18))
    review.preview()
    reference = boundary_info(review.parts[0]).background
    assert reference.method == "outside"
    draw(panel.view, 0.592, 0.615, 4200, 4300)
    estimate = tools.annotator.pending.estimate
    assert estimate.background == reference
    assert estimate.settings == review.settings == SnapSettings(threshold_db=18)
    assert (estimate.rough.low, estimate.rough.high) == (song.low, song.high)
    assert tools.annotator.accept()
    _, kept = panel.annotations
    assert boundary_info(kept) == estimate
    assert near(kept.start, 0.60) and near(kept.stop, 0.61)


def test_manual_review_never_runs_detector(window, wav, monkeypatch, app):
    from PySide6.QtWidgets import QMenu

    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    song, other = review_song(), review_song(0.78, 0.96)
    assert panel.store_annotations([song, other])
    original = file_of(wav).read_bytes()
    assert review.manual_action in window.annotate_menu.actions()
    assert not review.manual_action.isChecked()
    review.manual_action.trigger()

    def unexpected(*args, **kwargs):
        pytest.fail("A manual review must not ask the detector for suggestions")

    for name in (
        "_review.propose",
        "_review.song_background",
        "_annotating.snap",
        "_annotating.split",
        "_annotating._split_annotations",
    ):
        monkeypatch.setattr("soundlab." + name, unexpected)
    editor.choose(0)
    key(view, Qt.Key.Key_2, CONTROL)
    app.processEvents()
    assert review.manual and review.song == song
    assert "Manual review" in review.summary.text()
    assert "proposed" not in review.summary.text()
    assert not review.manual_action.isEnabled()
    assert tools.form.isHidden()
    assert all(
        w.isHidden()
        for w in (
            review.preview_button,
            review.apply_button,
            review.discard_button,
            review.defaults,
        )
    )
    review.edit(SnapSettings(dip_db=10))
    review.preview()
    review.defaults.click()
    assert not review.apply() and not review.timer.isActive()
    assert not view.preview and not review.parts and review.document is None
    review.step(1)
    assert review.manual and review.song == other and not view.preview
    review.step(-1)
    assert file_of(wav).read_bytes() == original
    draw(view, 0.588, 0.617, 5000, 5000)
    assert editor.pending.manual and editor.pending.estimate is None
    assert view.rough is None
    key(view, Qt.Key.Key_Return)
    first = panel.annotations[editor.chosen]
    assert first.parent == song.id and first.channel == song.channel
    assert near(first.start, 0.588) and near(first.stop, 0.617)
    assert (first.low, first.high) == (song.low, song.high)
    assert (
        boundary_info(first).method == "manual"
        and boundary_info(first).previous is None
    )
    menu = QMenu(panel)
    panel.annotation_menu.emit(menu, editor.chosen)
    assert not any("Recalculate" in a.text() for a in menu.actions())
    key(view, Qt.Key.Key_Return, SHIFT)
    key(view, Qt.Key.Key_R, CONTROL)
    assert not review.recalculate(first)
    assert not editor.pending and not view.preview
    assert review.correct(first, 0, (first.start + first.stop) // 2)
    review.merge_selected(-1)
    assert len(panel.annotations) == 3
    assert review.decide("reviewed") and "Reviewed" in review.summary.text()
    assert panel.undo() and panel.redo()
    assert review.manual and not view.preview
    review.close()
    assert not review.manual and review.manual_action.isChecked()
    assert review.manual_action.isEnabled() and not tools.form.isHidden()


def test_annotation_section_follows_review_mode(window, app):
    panel, tools = window.panel, window.tools
    section = tools.section
    if section is None:
        pytest.skip("Sound Explorer before folding sections")
    assert panel.store_annotations([review_song()])
    review = tools.review
    window.resize(950, 500)
    panel.settings_action.setChecked(True)
    tools.form.more.setChecked(True)
    settings = tools.settings
    section.setExpanded(False)
    assert tools.settings == settings
    review.manual_action.trigger()
    review.action.trigger()
    assert review.manual and section.isHidden()
    review.close()
    assert not section.isHidden() and not section.isExpanded()
    review.manual_action.trigger()
    review.action.trigger()
    app.processEvents()
    assert section.isExpanded() and tools.form.advanced.isVisible()
    assert section.button.text() == "Syllable segmentation"
    threshold = tools.form.threshold_db
    viewport = panel.settings_panel.viewport()
    assert viewport.rect().contains(
        threshold.mapTo(viewport, threshold.rect().center())
    )


def test_manual_review_channels_tab_and_return_to_assisted(window, wav):
    from PySide6.QtWidgets import QMenu

    panel, tools = window.panel, window.tools
    editor, review, view = tools.annotator, tools.review, panel.view
    song = review_song(channel=None)
    assert panel.store_annotations([song])
    review.manual_action.trigger()
    menu = QMenu(panel)
    panel.annotation_menu.emit(menu, 0)
    assert "manually" in menu.actions()[0].text()
    menu.actions()[0].trigger()
    assert review.manual and not review.editable
    review.channel.setCurrentIndex(2)
    assert review.editable and not view.preview
    draw(view, 0.592, 0.615, 4500, 5500)
    assert editor.accept_and_next() and editor.pending.manual
    assert not editor.accept() and editor.pending.estimate is None
    assert editor.accept()
    assert all(
        a.channel == 1 and boundary_info(a).method == "manual"
        for a in panel.annotations
        if a.parent
    )
    assert panel.undo() and panel.undo() and panel.annotations == [song]
    assert review.decide("excluded", "overlap")
    draw(view, 0.6, 0.7, 4500, 5500)
    assert not editor.pending
    assert review.decide("reopen")
    assert panel.open(wav)
    assert not review.song_id and review.manual_action.isChecked()
    review.action.trigger()
    assert review.manual and not review.document
    review.close()
    review.manual_action.trigger()
    review.action.trigger()
    review.channel.setCurrentIndex(2)
    assert not review.manual and len(view.preview) == len(TRILL)
    assert review.preview_button.isVisible() and not tools.form.isHidden()
    review.edit(SnapSettings(threshold_db=18))
    assert review.timer.isActive()
    review.close()
    review.manual_action.trigger()
    review.action.trigger()
    review.channel.setCurrentIndex(2)
    QTest.qWait(90)
    assert review.manual and not view.preview and not review.document
