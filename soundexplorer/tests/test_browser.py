"""The browser window, driven without a display."""

import dataclasses
import math
import os
import time
from unittest.mock import patch

import numpy as np
import pytest
from conftest import bext_chunk, ramp

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("yaml")

from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QImage, QPainter, QWheelEvent
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QMessageBox,
)

from sound import ArraySound, open_sound
from soundexplorer._navigation import _MIN_SPAN
from soundexplorer._view import _clock, _duration, _round_duration
from soundexplorer.browser import (
    BrowserPanel,
    BrowserWindow,
    Selection,
    ViewSettings,
    colormap_colors,
    take_options,
)
from soundexplorer.explorer import _BROWSER_TAB, _INFO_TAB, ExplorerWindow
from soundexplorer.inspector import tree_items


@pytest.fixture
def wav(make_wav):
    t = np.arange(96000) / 48000
    left = 16000 * np.sin(2 * np.pi * 3000 * t)
    right = 16000 * np.sin(2 * np.pi * 12000 * t)
    return make_wav(
        "rec.wav",
        np.stack([left, right], axis=1),
        extra=bext_chunk("2025-05-03", "04:12:10"),
    )


@pytest.fixture
def window(app, wav):
    window = BrowserWindow(wav)
    window.show()
    app.processEvents()
    assert window.panel.view.finish()
    yield window
    window.close()


def brightest_row(view):
    """The image row that is brightest, as a fraction of the height from 0 Hz."""
    pixels = view._picture.pixels
    return 1 - (pixels & 0xFF00).sum(axis=1).argmax() / (pixels.shape[0] - 1)


def test_starts_empty_with_a_hint(app):
    window = BrowserWindow()
    assert window.windowTitle() == "Sound Browser"
    assert "drop one here" in window.panel.message.text()
    assert window.panel.currentIndex() == 0
    assert not window._view_actions[0].isEnabled()


def test_shows_a_file_from_beginning_to_end(window):
    view = window.panel.view
    assert window.windowTitle() == "rec.wav — Sound Browser"
    assert (view.start, view.stop) == (0.0, 96000.0)
    assert view.scan.status().done and not view.scan.status().sampled
    picture = view._picture
    assert picture.image.width() == view.overview_request.width == view.width() - 62
    assert picture.image.height() == 241
    assert brightest_row(view) == pytest.approx(3000 / 24000, abs=0.01)
    assert picture.amplitude == pytest.approx(0.49, abs=0.01)
    quality = (
        "Complete overview · hop 120 frames"
        if view.scan.status().hop_frames
        else "Full scan"
    )
    assert window.panel.status.text().startswith(
        f"View duration: 0:00:02.000 · 1.78 ms per pixel · {quality} · finished"
    )
    assert not window.grab().isNull()


def test_opening_another_sound_restores_all_channels(window):
    panel = window.panel
    panel.show_channels([1])
    panel.show_sound(ArraySound(np.zeros((4800, 4)), samplerate=48000))
    assert panel.view.finish()
    assert panel.view.channels == (0, 1, 2, 3)
    assert panel.view.played == (0,)
    assert tuple(panel.view._pictures) == panel.view.channels
    assert panel.channel.text() == "All channels"


def test_channel_and_window_change_the_picture(window):
    panel, view = window.panel, window.panel.view
    assert [a.text() for a in panel._channel_actions] == ["ch0", "ch1"]
    assert panel.channel.text() == "All channels"
    assert view.played == (0,)
    assert all(action.isChecked() for action in panel._channel_actions)
    panel.show_channels([1])
    assert panel.channel.text() == "ch1"
    assert view.finish()
    assert brightest_row(view) == pytest.approx(0.5, abs=0.01)
    panel.window_duration.setCurrentIndex(panel.window_duration.findText("6"))
    assert view.finish()
    assert view._picture.image.height() == 145
    panel.statistic.setCurrentIndex(1)
    assert view.settings.statistic == "max"
    assert brightest_row(view) == pytest.approx(0.5, abs=0.01)


def test_settings_are_in_a_panel_that_is_hidden_at_first(window, app):
    panel, view = window.panel, window.panel.view
    assert panel.settings_panel.isHidden()
    width = view.width()
    panel.settings_action.trigger()
    app.processEvents()
    assert panel.settings_panel.isVisible()
    assert view.width() < width
    assert panel.settings_panel.width() == panel._settings_width
    assert view.finish()
    assert view._picture.image.width() == view.width() - 62
    panel.db_range.setValue(40)
    assert view.settings.db_range == 40
    panel.settings_action.trigger()
    app.processEvents()
    assert panel.settings_panel.isHidden()
    assert view.width() == width


def test_settings_sections_fold_independently(window, app, tmp_path):
    panel = window.panel
    store = QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)
    panel.restore(store)
    panel.settings_action.setChecked(True)
    app.processEvents()
    spec, colours, playing, extra = panel._sections.values()
    assert {key: section.button.text() for key, section in panel._sections.items()} == {
        "spectrogram": "Spectrogram",
        "colours": "Colour scale",
        "playing": "Playback",
        "also_show": "Overlays",
    }
    assert panel.window_duration.isVisible() and panel.db_range.isVisible()
    assert not panel.play_gain.isVisible() and not panel.guides.isVisible()
    before = panel.view.settings
    width = panel.view.width()
    height = panel._settings_inside.sizeHint().height()
    edits = []
    panel.settings_changed.connect(lambda: edits.append(True))
    button = spec.button
    QTest.mouseClick(
        button, Qt.MouseButton.LeftButton, pos=QPoint(button.width() - 6, 8)
    )
    app.processEvents()
    assert not panel.window_duration.isVisible() and colours.isExpanded()
    assert panel._settings_inside.sizeHint().height() < height
    playing.button.setFocus(Qt.FocusReason.TabFocusReason)
    QTest.keyClick(playing.button, Qt.Key.Key_Space)
    colours.setExpanded(False)
    colours.setExpanded(True)
    app.processEvents()
    assert panel.play_gain.isVisible() and not extra.isExpanded()
    assert panel.db_range.isVisible() and not panel.db_high.isVisible()
    assert panel.view.settings == before and not edits and panel.view.width() == width

    other = BrowserWindow()
    other.panel.restore(store)
    assert [s.isExpanded() for s in other.panel._sections.values()] == [
        False,
        True,
        True,
        False,
    ]
    other.close()


def test_compact_settings_fit_calibrated_levels(calibrated, app):
    panel = calibrated.panel
    panel.settings_action.setChecked(True)
    app.processEvents()
    width = panel.settings_panel.width()
    panel.auto_levels.setCurrentIndex(panel.auto_levels.findData(False))
    app.processEvents()
    assert panel.settings_panel.width() == width
    assert panel.settings_panel.horizontalScrollBar().maximum() == 0
    for spin in (panel.db_high_calibrated, panel.db_low_calibrated):
        label = panel._levels_form.labelForField(spin)
        assert label.isVisible() and "\n" in label.text()
        assert label.height() >= label.sizeHint().height()
        assert spin.width() >= spin.minimumSizeHint().width()


def test_section_preferences_are_separate_from_view_settings(window, tmp_path):
    panel = window.panel
    store = QSettings(str(tmp_path / "layout.ini"), QSettings.Format.IniFormat)
    store.setValue("window_ms", 123)
    store.setValue("panel/sections/tool", False)
    panel.restore_sections(store)
    assert panel.window_ms != 123 and panel.store is None
    section = panel.add_settings_section("tool", "Tool", QComboBox())
    assert not section.isExpanded()
    section.setTitle("Another title")
    section.setExpanded(True)
    assert store.value("panel/sections/tool", type=bool)
    with pytest.raises(ValueError):
        panel.add_settings_section("tool", "Duplicate", QComboBox())


def test_settings_last_between_sessions(app, wav, tmp_path):
    def store():
        return QSettings(str(tmp_path / "browser.ini"), QSettings.Format.IniFormat)

    first = BrowserWindow(wav)
    first.panel.restore(store())
    assert first.panel.view.settings == ViewSettings(nfft=480)
    assert not first.panel.settings_action.isChecked()
    first.panel.set_window_ms(6.25)
    first.panel.statistic.setCurrentIndex(1)
    first.panel.db_range.setValue(45)
    first.panel.settings_action.trigger()
    first.close()

    second = BrowserWindow(wav)
    second.panel.restore(store())
    second.show()
    app.processEvents()
    assert second.panel.view.settings == ViewSettings(
        nfft=300, statistic="max", db_range=45
    )
    assert second.panel.window_ms == 6.25
    assert second.panel.settings_panel.isVisible()
    assert second.panel.view.finish()
    assert second.panel.view._picture.image.height() == 151
    second.close()


def test_settings_that_make_no_sense_are_not_taken(app, tmp_path):
    store = QSettings(str(tmp_path / "browser.ini"), QSettings.Format.IniFormat)
    store.setValue("nfft", 2048)
    store.setValue("window_ms", float("nan"))
    store.setValue("statistic", "median")
    store.setValue("db_range", 100000)
    window = BrowserWindow()
    window.panel.restore(store)
    assert window.panel.view.settings == ViewSettings(db_range=140)
    assert window.panel.window_ms == 10


def test_window_follows_effective_rate_and_keeps_duration(app, wav, tmp_path):
    from sound import write_sidecar

    panel = BrowserPanel()
    store = QSettings(str(tmp_path / "duration.ini"), QSettings.Format.IniFormat)
    store.setValue("nfft", 4096)
    panel.restore(store)
    try:
        assert panel.window_ms == 10
        panel.set_window_ms(12)
        assert panel.open(wav)
        assert panel.view.overview_request.nfft == 576
        sidecar = write_sidecar(wav, samplerate=47900.5)
        assert panel.open(sidecar)
        assert panel.view.overview_request.nfft == 575
        assert panel.window_frames.text() == "575 frames"
        panel.show_sound(ArraySound(np.zeros((4000, 1)), samplerate=44100))
        assert panel.view.overview_request.nfft == 529
        assert panel.window_ms == store.value("window_ms", type=float) == 12
    finally:
        panel.release()


def test_window_edit_and_presets(window):
    panel = window.panel
    panel.settings_action.setChecked(True)
    box = panel.window_duration
    editor = box.lineEdit()
    for text, expected in [("5.125", 5.125), ("0", 5.125), ("bad", 5.125), ("1", 1)]:
        editor.selectAll()
        QTest.keyClicks(editor, text)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        assert panel.window_ms == expected
        assert float(box.currentText()) == expected
        assert panel.view.settings.nfft == round(expected * 48)
    box.setCurrentIndex(box.findText("10"))
    assert panel.window_ms == 10
    for invalid in [0, -1, math.inf, math.nan]:
        with pytest.raises(ValueError):
            panel.set_window_ms(invalid)
    assert panel.window_ms == 10


def test_window_limits_and_rounding(app):
    panel = BrowserPanel()
    try:
        panel.show_sound(ArraySound(np.zeros((100, 1)), samplerate=1000))
        for duration, frames in [(0.5, 4), (4.5, 4), (5.5, 6), (10000, 8192)]:
            panel.set_window_ms(duration)
            assert panel.view.settings.nfft == frames
            assert panel.window_ms == duration
            assert ("Limited" in panel.window_frames.text()) == (
                round(duration) != frames
            )
    finally:
        panel.release()


def test_zero_padding_gives_more_bins(window):
    panel, view = window.panel, window.panel.view
    panel.padding.setCurrentIndex(2)
    assert view.settings.padding == 4
    assert view.finish()
    assert view._picture.image.height() == 961
    assert brightest_row(view) == pytest.approx(3000 / 24000, abs=0.005)


def test_colormaps_and_fixed_levels(window):
    panel, view = window.panel, window.panel.view
    form = panel._levels_form
    assert form.isRowVisible(panel.db_range) and not form.isRowVisible(panel.db_high)
    measured = view._picture.available
    following = view._picture.pixels[:, measured].copy()

    panel.colormap.setCurrentIndex(panel.colormap.findData("grey"))
    assert view.settings.colormap == "grey"
    grey = view._picture.pixels[:, measured]
    assert (grey != following).any()
    assert ((grey >> 16 & 0xFF) == (grey & 0xFF)).all()
    # White is the lowest level: the tone is the darkest row.
    loudest = (following & 0xFF00).sum(axis=1).argmax()
    assert (grey & 0xFF).sum(axis=1).argmin() == loudest

    panel.auto_levels.setCurrentIndex(1)
    assert view.settings.auto_levels is False
    assert not form.isRowVisible(panel.db_range) and form.isRowVisible(panel.db_low)
    # The tone is 6 dB below full scale: between these levels it is all white,
    panel.db_high.setValue(20)
    panel.db_low.setValue(15)
    assert (view._picture.pixels[:, measured] == 0xFFFFFFFF).all()
    # and with the highest colour below it, it is black.
    panel.db_high.setValue(-10)
    assert panel.db_low.value() == -15  # stays under the highest
    assert (view._picture.pixels == 0xFF000000).any()


def test_scale_bar_is_a_round_part_of_the_view(window, app):
    panel, view = window.panel, window.panel.view
    assert view.settings.scale_bar
    duration, length = view._scale_bar()  # 2 s are shown
    assert duration == 0.2
    assert length == pytest.approx((view.width() - 62) / 10)
    with_bar = window.grab().toImage()
    panel.scale_bar.setChecked(False)
    app.processEvents()
    assert not view.settings.scale_bar
    assert window.grab().toImage() != with_bar


def test_round_durations():
    assert [_round_duration(s) for s in (0.00037, 0.0031, 0.9, 7, 4000, 400000)] == [
        pytest.approx(0.0002),
        0.002,
        0.5,
        5,
        3600,
        4 * 86400,
    ]
    assert [_duration(s) for s in (0.0002, 0.5, 5, 120, 7200, 4 * 86400)] == [
        "0.2 ms",
        "500 ms",
        "5 s",
        "2 min",
        "2 h",
        "4 d",
    ]


def shift_drag(view, begin, end):
    shift = Qt.KeyboardModifier.ShiftModifier
    QTest.mousePress(view, Qt.MouseButton.LeftButton, shift, QPoint(*begin))
    QTest.mouseMove(view, QPoint(*end))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, shift, QPoint(*end))


def test_shift_drag_selects_time_and_frequencies(window, app):
    view = window.panel.view
    plot = view._plot_rect()
    left, width = int(plot.left()), int(plot.width())
    middle = int(plot.center().y())
    bare = window.grab().toImage()
    # From right to left and from the middle to the top.
    shift_drag(view, (left + width // 2, middle), (left + width // 4, int(plot.top())))
    selection = view.selection
    assert selection.start == pytest.approx(24000, abs=200)
    assert selection.stop == pytest.approx(48000, abs=200)
    assert selection.low == pytest.approx(12000, abs=100)
    assert selection.high == 24000
    # Said at the selection itself, and in the status line only if not there.
    assert "selected" not in window.panel.status.text()
    window.panel.selection_labels.setChecked(False)
    assert "selected 0:00:00.5" in window.panel.status.text()
    assert "–24.00 kHz" in window.panel.status.text()
    assert window.grab().toImage() != bare

    view.zoom_to_selection()
    margin = 0.05 * (selection.stop - selection.start)
    assert view.start == pytest.approx(selection.start - margin)
    assert view.stop == pytest.approx(selection.stop + margin)
    assert view.selection == selection  # zooming keeps it
    view.show_all()

    # In the oscillogram only time is selected, and not beyond the sound.
    wave = int(view._wave_rect().center().y())
    shift_drag(view, (left + width // 2, wave), (left + 2 * width, wave))
    assert (view.selection.low, view.selection.high) == (0, 24000)
    assert view.selection.stop == 96000
    parts = window.panel.status.text().split(" · ")
    assert [p for p in parts if p.startswith("selected")] == ["selected 0:00:01.000"]

    shift_drag(view, (left + 50, middle), (left + 50, middle))  # a Shift-click
    assert view.selection is None


def drag(view, begin, end, modifier=Qt.KeyboardModifier.NoModifier):
    QTest.mousePress(view, Qt.MouseButton.LeftButton, modifier, QPoint(*begin))
    QTest.mouseMove(view, QPoint(*end))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, modifier, QPoint(*end))


def test_ctrl_drag_selects_time_alone(window):
    view = window.panel.view
    plot = view._plot_rect()
    left, width = int(plot.left()), int(plot.width())
    middle = int(plot.center().y())
    ctrl = Qt.KeyboardModifier.ControlModifier
    drag(view, (left + width // 4, middle), (left + width // 2, middle + 40), ctrl)
    selection = view.selection
    assert selection.start == pytest.approx(24000, abs=200)
    assert selection.stop == pytest.approx(48000, abs=200)
    assert (selection.low, selection.high) == (0, 24000)
    drag(view, (left + 50, middle), (left + 50, middle), ctrl)  # a Ctrl-click
    assert view.selection is None


def test_sides_and_corners_of_the_selection_can_be_dragged(window):
    view = window.panel.view
    view.select(24000, 48000, 6000, 12000)
    QApplication.processEvents()  # the selection is described: less room
    x0, x1, y0, y1 = (round(v) for v in view._selection_rect())
    x, y = (x0 + x1) // 2, (y0 + y1) // 2
    cursors = Qt.CursorShape

    # The pointer shows what can be taken hold of.
    for place, cursor in (
        ((x0 + 2, y), cursors.SizeHorCursor),
        ((x1 - 2, y), cursors.SizeHorCursor),
        ((x, y0 - 3), cursors.SizeVerCursor),
        ((x0, y0), cursors.SizeFDiagCursor),
        ((x1, y0), cursors.SizeBDiagCursor),
        ((x, y), cursors.ArrowCursor),
        ((x0 - 20, y), cursors.ArrowCursor),
        ((x, y1 + 20), cursors.ArrowCursor),
    ):
        QTest.mouseMove(view, QPoint(*place))
        assert view.cursor().shape() == cursor, place

    # A side moves alone, and by as much as the pointer does.
    drag(view, (x1 - 2, y), (x1 + 98, y + 30))
    moved = view.selection
    assert (moved.start, moved.low, moved.high) == (24000, 6000, 12000)
    assert view._x_of(moved.stop) == pytest.approx(x1 + 100, abs=1)
    assert (view.start, view.stop) == (0, 96000)  # the view stayed

    drag(view, (x, y0 + 2), (x, y0 - 28))
    assert view.selection.high > 12000
    assert view.selection.low == 6000 and view.selection.stop == moved.stop

    # A corner moves two sides; past the sides across they change places.
    view.select(24000, 48000, 6000, 12000)
    drag(view, (x0, y1), (x1 + 50, y0 - 50))
    turned = view.selection
    assert (turned.start, turned.low) == (48000, 12000)
    assert turned.stop > 48000 and turned.high > 12000

    # Dragged out of the picture it ends at the end, and is never let go of.
    view.select(24000, 48000, 6000, 12000)
    drag(view, (x1, y), (view.width() + 500, y))
    assert (view.selection.start, view.selection.stop) == (24000, 96000)
    view.select(24000, 48000, 6000, 12000)
    drag(view, (x1, y), (x0, y))
    assert view.selection is not None

    # In the oscillogram the sides of time can be dragged as well.
    view.select(24000, 48000, 6000, 12000)
    wave = int(view._wave_rect().center().y())
    drag(view, (x0, wave), (x0 - 40, wave))
    assert view.selection.start < 24000 and view.selection.stop == 48000
    assert (view.selection.low, view.selection.high) == (6000, 12000)

    # Of all frequencies, it becomes a band when its top is dragged down.
    view.select(24000, 48000)
    plot = view._plot_rect()  # smaller, now that the selection is described
    drag(view, (x, int(plot.top()) + 1), (x, int(plot.center().y())))
    assert view.selection.low == 0
    assert view.selection.high == pytest.approx(12000, abs=200)

    # Elsewhere a drag still moves the view.
    view.zoom(0.5)
    start, selection = view.start, view.selection
    away = int(plot.right()) - 200
    drag(view, (away, y), (away + 100, y))
    assert view.start < start and view.selection == selection


def test_plain_drag_still_moves_and_keys_handle_the_selection(window):
    view = window.panel.view
    view.zoom(0.5)
    start = view.start
    plot = view._plot_rect()
    x, y = int(plot.center().x()), int(plot.center().y())
    none = Qt.KeyboardModifier.NoModifier
    QTest.mousePress(view, Qt.MouseButton.LeftButton, none, QPoint(x, y))
    QTest.mouseMove(view, QPoint(x + 100, y))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, none, QPoint(x + 100, y))
    assert view.start < start and view.selection is None

    view.select(50000, 40000, 5000, 1e9)  # in any order, cut to what there is
    assert view.selection == Selection(40000, 50000, 5000, 24000)
    QTest.keyClick(view, Qt.Key.Key_Return)
    assert (view.start, view.stop) == (39500, 50500)
    QTest.keyClick(view, Qt.Key.Key_Escape)
    assert view.selection is None
    view.select(100, 100)
    assert view.selection is None


def test_frequencies_are_zoomed_and_moved(window, app):
    window.panel.show_channels([0])
    view = window.panel.view
    plot = view._plot_rect()
    x, middle = int(plot.center().x()), plot.center().y()
    assert view.band is None and (view.low, view.high) == (0, 24000)
    whole = window.grab().toImage()

    # With Ctrl, the wheel zooms frequencies at the pointer, and not time.
    def wheel(x, y, turned, modifiers=Qt.KeyboardModifier.NoModifier):
        place = QPointF(x, y)
        event = QWheelEvent(
            place,
            view.mapToGlobal(place),
            QPoint(),
            QPoint(0, turned),
            Qt.MouseButton.NoButton,
            modifiers,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(view, event)

    wheel(x, middle, 120, Qt.KeyboardModifier.ControlModifier)
    assert (view.low, view.high) == pytest.approx((3000, 21000))
    assert (view.start, view.stop) == (0, 96000)
    assert view._frequency_at(middle) == pytest.approx(12000)
    assert view._y_of(12000) == pytest.approx(middle)
    assert window.grab().toImage() != whole
    # So does the wheel on the frequency axis; there a drag moves them.
    wheel(10, plot.bottom(), 120)
    assert (view.low, view.high) == pytest.approx((3000, 16500))
    drag(view, (10, int(middle)), (10, int(middle + plot.height() / 3)))
    assert (view.low, view.high) == pytest.approx((7500, 21000), abs=30)
    drag(view, (10, int(middle)), (10, 0))  # not beyond 0 Hz
    assert (view.low, view.high) == pytest.approx((0, 13500))
    # The 3 kHz of channel 0 is where it belongs, and what is selected too.
    assert brightest_row(view) == pytest.approx(0.125, abs=0.01)
    view.select(24000, 72000, 2700, 5400)
    app.processEvents()  # the selection is described: less room
    plot = view._plot_rect()
    _, _, top, bottom = view._selection_rect()
    assert top == pytest.approx(plot.bottom() - 0.4 * plot.height())
    assert bottom == pytest.approx(plot.bottom() - 0.2 * plot.height())
    QTest.keyClick(view, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
    assert (view.low, view.high) == pytest.approx((2565, 5535))
    assert (view.start, view.stop) == (21600, 74400)
    QTest.keyClick(view, Qt.Key.Key_PageUp)
    assert view.low == pytest.approx(2565 + 594)
    QTest.keyClick(view, Qt.Key.Key_Down, Qt.KeyboardModifier.ControlModifier)
    assert view.high - view.low == pytest.approx(5940)
    assert not window.grab().isNull()
    # Not closer than is of use; and all again with a double click there.
    view.zoom_band(1e-9)
    assert view.high - view.low == pytest.approx(120)
    QTest.mouseDClick(view, Qt.MouseButton.LeftButton, pos=QPoint(10, int(middle)))
    assert view.band is None and (view.low, view.high) == (0, 24000)

    # The highest colour is the highest level of what is shown: of the soft
    # there is more to see without the loud.
    view.clear_selection()
    view.show_all()
    assert view.finish()
    dark = (view._picture.pixels == view._picture.pixels.min()).mean()
    view.set_band(6000, 9000)
    assert (view._picture.pixels == view._picture.pixels.min()).mean() < dark


def test_times_and_frequencies_are_written_at_the_selection(window, app):
    window.panel.show_channels([0])
    panel, view = window.panel, window.panel.view
    plot = view._plot_rect()

    def check(*texts):
        labels = view._selection_labels()
        assert [text for _, text in labels] == list(texts)
        boxes = [box for box, _ in labels]
        assert all(plot.contains(box) for box in boxes)
        for i, box in enumerate(boxes):
            assert not any(box.intersects(other) for other in boxes[i + 1 :])
        return boxes

    # The recording began at 4:12:10. Outside what is selected, by its sides.
    view.select(24000, 72000, 6000, 18000)
    begin, end, high, low, length = check(
        "4:12:10.500", "4:12:11.500", "18.00 kHz", "6.00 kHz", "1.000 s"
    )
    x0, x1, y0, y1 = view._selection_rect()
    assert begin.right() <= x0 and begin.top() >= y1
    assert end.left() >= x1 and end.top() >= y1
    assert high.right() <= x0 and high.top() >= y0 and low.bottom() <= y1
    assert length.bottom() <= y0
    assert length.center().x() == pytest.approx((x0 + x1) / 2, abs=1)
    assert not window.grab().isNull()
    # Of all frequencies there are none to say, and no room below.
    view.select(24000, 72000)
    begin, end, length = check("4:12:10.500", "4:12:11.500", "1.000 s")
    assert begin.right() <= x0 and end.left() >= x1 and length.top() >= plot.top()
    # Flat, at the edges, or partly out of view: each still has a place, or
    # is left out.
    view.select(0, 96000, 0, 300)
    check("4:12:10.000", "4:12:12.000", "0.00 – 0.30 kHz", "2.000 s")
    view.select(40000, 40400, 23000, 24000)
    check("4:12:10.833", "4:12:10.842", "23.00 – 24.00 kHz", "8.3 ms")
    view.select(24000, 72000, 6000, 18000)
    view.set_view(48000, 96000)
    check("4:12:11.500", "18.00 kHz", "6.00 kHz", "1.000 s")
    view.set_view(80000, 96000)
    assert view._selection_labels() == []

    panel.selection_labels.setChecked(False)
    assert not view.settings.selection_labels
    assert not window.grab().isNull()


def test_what_is_selected_is_described_and_measured(window, app):
    window.panel.show_channels([0])
    panel, view, info = window.panel, window.panel.view, window.panel.info
    assert info.isHidden()
    view.select(24000, 72000, 2000, 4000)
    assert info.isVisible()
    where, measuring = info.text().split("\n")
    # The recording began at 04:12:10.
    assert where == (
        "Selected 4:12:10.500 – 4:12:11.500 · 0:00:01.000 · "
        "frames 24000–72000 · 2.00 – 4.00 kHz"
    )
    assert measuring == "Measuring…"
    assert info.finish()
    # Channel 0 is a tone of 3 kHz at half the full scale.
    assert info.text().split("\n")[1] == (
        "Peak frequency 3.00 kHz · level -6.2 dB · largest sample -6.2 dB"
    )
    panel.show_channels([1])  # 12 kHz: little of it in this band
    assert info.finish()
    level = float(info.text().split("level ")[1].split(" dB")[0])
    assert level < -60

    panel.selection_info.setChecked(False)
    assert info.isHidden()
    panel.selection_info.setChecked(True)
    assert info.isVisible() and info.finish()
    view.clear_selection()
    assert info.isHidden()


def test_channels_are_shown_one_below_the_other(window, app):
    panel, view = window.panel, window.panel.view
    everything, _, left, right = panel.channel.menu().actions()
    right.trigger()
    assert view.channels == (0,)
    assert panel.channel.text() == "ch0"
    alone = view._plot_rect()
    everything.trigger()
    assert view.channels == (0, 1) and view.channel == 0
    assert panel.channel.text() == "All channels"
    assert left.isChecked() and right.isChecked()
    assert view.finish()
    upper, lower = view._plot_rect(0), view._plot_rect(1)
    assert upper.top() < alone.top() and lower.bottom() == alone.bottom()
    assert view._wave_rect(1).top() > upper.bottom()
    assert upper.height() == pytest.approx(lower.height(), abs=1)
    # 3 kHz above, 12 kHz below, and as bright: they are to one scale.
    rows = {}
    for channel, picture in view._pictures.items():
        strength = picture.pixels.astype(np.int64).sum(axis=1)
        rows[channel] = 1 - strength.argmax() / (len(strength) - 1)
    assert rows[0] == pytest.approx(0.125, abs=0.01)
    assert rows[1] == pytest.approx(0.5, abs=0.01)
    assert view._pictures[0].pixels.max() == view._pictures[1].pixels.max()
    assert not window.grab().isNull()

    # What is selected in one is selected in all, by the scale of that one;
    # and the channel clicked in is the one that is played.
    heard = []
    view.listened.connect(lambda: heard.append(view.channel))
    x = int(lower.left()) + 100
    shift_drag(view, (x, int(lower.center().y())), (x + 200, int(lower.top())))
    assert view.channel == 1 and heard == [1]
    assert view.selection.low == pytest.approx(12000, abs=200)
    assert view.selection.high == 24000
    for lane in (0, 1):
        _, _, top, bottom = view._selection_rect(lane)
        plot = view._plot_rect(lane)
        assert top == plot.top()
        assert bottom == pytest.approx(plot.center().y(), abs=2)
    # A side of it can be dragged in the other.
    app.processEvents()  # the selection is described: less room
    x0, x1, y0, y1 = (round(v) for v in view._selection_rect(0))
    drag(view, ((x0 + x1) // 2, y1), ((x0 + x1) // 2, y1 + 30))
    assert view.selection.low < 11000 and view.channel == 0

    view.select(24000, 72000, 2000, 4000)
    assert panel.info.finish()
    where, first, second = panel.info.text().split("\n")
    assert first.startswith("ch0: Peak frequency 3.00 kHz · level -6.2 dB")
    assert second.startswith("ch1: Peak frequency ")
    assert float(second.split("level ")[1].split(" dB")[0]) < -60

    # The ticks say what is shown; the last one stays.
    left.trigger()
    assert view.channels == (1,) and view.channel == 1
    assert panel.channel.text() == "ch1" and not left.isChecked()
    right.trigger()
    assert view.channels == (1,) and right.isChecked()
    assert view.finish()
    assert view._plot_rect().height() > upper.height()
    assert brightest_row(view) == pytest.approx(0.5, abs=0.01)


def test_stereo_channel_selection(window):
    panel, view = window.panel, window.panel.view
    heard = []
    view.listened.connect(lambda: heard.append(view.played))
    panel.show_channels([0])
    panel.play_stereo.setChecked(True)
    assert view.played == (0,) and heard == []  # one is shown: no pair
    panel.show_channels([0, 1])
    assert view.played == (0, 1) and heard == [(0, 1)]
    view.listen(1)  # the lowest: with the one above it, which stays left
    assert view.channel == 1 and view.played == (0, 1) and len(heard) == 1
    assert not window.grab().isNull()
    panel.play_stereo.setChecked(False)
    panel.play_stereo.setChecked(True)
    panel.show_channels([0])
    assert heard == [(0, 1), (1,), (0, 1), (0,)]


def test_two_channels_are_played_in_stereo(window):
    if QMediaDevices.defaultAudioOutput().isNull():
        pytest.skip("no audio output")
    panel, view, player = window.panel, window.panel.view, window.panel.player
    player.volume = 0.0
    panel.play_stereo.setChecked(True)
    view.listen(1)
    view.select(24000, 36000)
    panel.toggle_play()
    assert player.active, player.error
    feed = player.feed
    assert feed.channels == (0, 1)
    # While it plays: one channel again, the pair, and what is shown.
    panel.play_stereo.setChecked(False)
    assert feed.channels == (1,)
    panel.play_stereo.setChecked(True)
    assert feed.channels == (0, 1)
    panel.show_channels([0])
    assert feed.channels == (0,)
    player.stop()


def test_playing_what_is_selected(window, app):
    if QMediaDevices.defaultAudioOutput().isNull():
        pytest.skip("no audio output")
    panel, view, player = window.panel, window.panel.view, window.panel.player
    player.volume = 0.0  # nobody needs to hear the tests
    assert panel.play_action.text() == "Play" and panel.play_action.isEnabled()
    assert not panel.stop_action.isEnabled()
    view.select(24000, 36000)  # a quarter of a second
    panel.play_action.trigger()
    assert player.active, player.error
    assert player.feed.pieces == [(24000, 36000)]
    assert panel.play_action.text() == "Pause" and panel.stop_action.isEnabled()

    panel.play_action.trigger()
    assert player.paused and panel.play_action.text() == "Play"
    panel.play_action.trigger()
    assert not player.paused

    seen = []
    deadline = time.monotonic() + 10
    while player.active and time.monotonic() < deadline:
        app.processEvents()
        seen.append(view.playhead)
        time.sleep(0.005)
    assert not player.active
    places = [frame for frame in seen if frame is not None]
    assert places == sorted(places)
    assert 24000 <= places[0] and places[-1] <= 36000 and places[-1] > 30000
    assert view.playhead is None
    assert panel.play_action.text() == "Play" and not panel.stop_action.isEnabled()

    # Selected frequencies are what is heard, louder and slower if so set.
    view.select(24000, 36000, 2000, 4000)
    panel.play_gain.setValue(20)
    panel.play_speed.setCurrentIndex(panel.play_speed.findData(0.5))
    panel.toggle_play()
    feed = player.feed
    assert feed.band == (2000, 4000) and feed.gain == 20
    assert feed.length * feed.ratio == pytest.approx(12000, abs=3)
    assert player._rate * feed.ratio == pytest.approx(24000)  # frames a second
    panel.play_filtered.setChecked(False)
    panel.play_gain.setValue(0)
    assert feed.band is None and feed.gain == 0  # while it plays
    panel.play_filtered.setChecked(True)
    assert feed.band == (2000, 4000)
    player.stop()
    view.select(24000, 36000)  # of all frequencies: nothing to filter
    panel.toggle_play()
    assert player.feed.band is None
    player.stop()
    panel.play_speed.setCurrentIndex(panel.play_speed.findData(1.0))

    # Without a selection it is from the view on, and the view goes along.
    view.clear_selection()
    view.set_view(24000, 36000)
    panel.toggle_play()
    assert player.feed.pieces == [(24000, 96000)]
    deadline = time.monotonic() + 10
    while view.start < 48000 and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert (view.start, view.stop) == (48000, 60000)  # two pages on
    assert view.start <= view.playhead < view.stop
    # Not for who looks elsewhere; and Stop ends it.
    view.set_view(0, 12000)
    deadline = time.monotonic() + 0.4
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.005)
    assert player.active and (view.start, view.stop) == (0, 12000)
    panel.stop_action.trigger()
    assert not player.active and view.playhead is None
    window.panel.show_message("")
    assert not panel.play_action.isEnabled()


def test_zooming_and_moving_stay_within_the_recording(window):
    view = window.panel.view
    view.zoom(0.5, at=0.0)
    assert (view.start, view.stop) == (0.0, 48000.0)
    view.pan(0.5)
    assert (view.start, view.stop) == (24000.0, 72000.0)
    view.pan(5)
    assert (view.start, view.stop) == (48000.0, 96000.0)
    view.zoom(1e-9)
    assert view.stop - view.start == pytest.approx(
        _MIN_SPAN * view.overview_request.width
    )
    assert view.finish()
    assert view._picture.start == view.start
    view.zoom(1e12)
    assert (view.start, view.stop) == (0.0, 96000.0)
    view.show_all()
    assert view.finish()


def test_a_file_that_cannot_be_opened_is_explained(app, tmp_path):
    broken = tmp_path / "broken.wav"
    broken.write_bytes(b"not audio at all")
    window = BrowserWindow(broken)
    assert window.panel.currentIndex() == 0
    assert "Could not open" in window.panel.message.text()
    assert window.panel.sound is None


def test_clock_labels():
    assert _clock(3723.5, 3600) == "1:02"
    assert _clock(3723.5, 5) == "1:02:03"
    assert _clock(3723.5, 0.1) == "1:02:03.500"


def test_what_is_selected_is_saved_to_a_new_file(window, app, wav, tmp_path):
    panel, view = window.panel, window.panel.view
    assert not panel.save_action.isEnabled()  # nothing is selected
    assert not panel.save_selection(tmp_path / "none.wav")
    view.select(24000.4, 35999.2, 2000, 4000)
    assert panel.save_action.isEnabled()
    heard = []
    panel.saved.connect(heard.append)
    target = tmp_path / "part.wav"
    assert panel.save_selection(target)
    assert not panel.save_action.isEnabled()  # one at a time
    assert panel.finish_saving()
    assert heard == [target] and panel.save_action.isEnabled()
    # The whole frames that the selection touches, of all channels and all
    # frequencies; and when it began.
    with open_sound(target) as part, open_sound(wav) as whole:
        assert (part.nframes, part.nchannels) == (12000, 2)
        assert (part.read_frames() == whole.read_frames(24000, 12000)).all()
        assert part.start_datetime == whole.datetime_at(24000)
    assert panel.status.text().startswith("Saved 0:00:00.250 to part.wav · ")
    view.select(0, 100)  # said of what was selected then
    assert "Saved" not in panel.status.text()

    # What goes wrong is said, and leaves nothing.
    said = []
    warn = QMessageBox.warning
    QMessageBox.warning = lambda *args: said.append(args[2])
    try:
        assert panel.save_selection(target)  # it exists
        assert not panel.finish_saving()
    finally:
        QMessageBox.warning = warn
    assert len(said) == 1 and "already exists" in said[0]
    assert {p.name for p in tmp_path.iterdir()} - {".part.sound.yaml.lock"} == {
        "part.wav",
        "rec.wav",
    }
    assert panel.save_selection(target, overwrite=True) and panel.finish_saving()
    with open_sound(target) as part:
        assert part.nframes == 100


def test_explorer_lists_what_the_browser_saves(app, wav):
    window = ExplorerWindow(wav)
    browser = window.browser
    assert browser.view.finish()
    browser.view.select(1000, 2000)
    assert browser.save_selection(wav.with_name("part.wav"))
    assert browser.finish_saving()
    # Finish iterating while the window still owns the tree.
    names = [item.text(0) for item in tree_items(window.tree)]
    assert "part.wav" in names
    # And goes on showing what it showed.
    assert browser.path == wav and browser.view.selection is not None
    assert [p.name for p in window.selected_paths()] == ["rec.wav"]
    window.close()


def test_explorer_browses_what_is_selected_when_looked_at(app, wav):
    window = ExplorerWindow(wav)
    assert window.tabs.currentIndex() == _BROWSER_TAB == 0  # it is in front
    assert window.browser.path == wav
    assert window.info.info is None  # and the others wait
    window.tabs.setCurrentIndex(_INFO_TAB)
    window.tree.clearSelection()
    window.select_path(wav)
    assert window.browser.sound is None
    window.tabs.setCurrentIndex(_BROWSER_TAB)
    assert window.browser.path == wav
    assert window.browser.view.finish()
    assert window.browser.view._picture is not None
    window.tree.clearSelection()
    assert window.browser.sound is None
    assert "Select an audio file" in window.browser.message.text()
    window.close()


def test_explorer_opens_info_during_a_scan(app, wav, monkeypatch):
    """Populate the inspector as a real overview starts, even on a fast machine."""
    import threading

    from soundexplorer._complete import GridJob
    from soundexplorer.inspector import InfoPanel

    started = threading.Event()
    resume = threading.Event()
    run = GridJob.run
    populate = InfoPanel._populate

    def scan(job, stop):
        started.set()
        if not resume.wait(5):
            raise TimeoutError("Inspector did not start populating")
        return run(job, stop)

    def inspect(panel, info):
        resume.set()
        populate(panel, info)

    monkeypatch.setattr(GridJob, "run", scan)
    monkeypatch.setattr(InfoPanel, "_populate", inspect)
    window = ExplorerWindow(wav.parent)
    try:
        for _ in range(3):
            started.clear()
            resume.clear()
            assert window.select_path(wav)
            assert started.wait(5)
            worker = window.browser.view._worker
            window.tabs.setCurrentIndex(_INFO_TAB)
            assert resume.is_set()
            assert window.info.path == wav and window.info.tree.topLevelItemCount()
            window.tabs.setCurrentIndex(_BROWSER_TAB)
            assert window.browser.view._worker is worker
            assert window.browser.view.finish()
            window.tree.clearSelection()
            assert not worker.is_alive()
    finally:
        resume.set()
        window.close()


# --- a Sound that is given, and browse() ----------------------------------


class _CountsClosing:
    """Wraps the ``close`` of a Sound to tell whether it was called."""

    def __init__(self, sound):
        self.closed = 0
        self._close = sound.close
        sound.close = self._closed

    def _closed(self):
        self.closed += 1
        self._close()


def test_embedded_panel_switches_ownership_and_can_be_released_twice(app, wav):
    panel = BrowserPanel("Choose a recording")
    with open_sound(wav) as borrowed:
        caller = _CountsClosing(borrowed)
        try:
            assert panel.open(wav)
            owned = _CountsClosing(panel.sound)
            panel.view.select(1000, 2000)
            panel.show_sound(borrowed, "Example")
            assert owned.closed == 1
            assert panel.title == "Example" and panel.view.selection is None
            assert not panel.reload()
            panel.view.select(2000, 3000)
            panel.release()
            panel.release()
            assert panel.sound is panel.source is panel.path is None
            assert panel.view.sound is panel.view.selection is None
            assert panel.message.text() == "Choose a recording"
            assert caller.closed == 0
            assert borrowed.read_frames(0, 10).shape[0] == 10
            assert panel.open(wav)
        finally:
            panel.release()


def test_failed_switch_clears_document_and_allows_retry(window, wav):
    panel = window.panel
    panel.view.select(1000, 2000)
    assert panel.annotate("first")
    panel.view.set_highlighted(0)
    panel.view.annotation_focus = panel.annotations[0].id
    original = panel.annotations_file.read_bytes()
    attempted = wav.with_name("second.wav")
    changes = []
    panel.changed.connect(
        lambda: changes.append(
            (
                panel.sound,
                panel.source,
                panel.annotations_file,
                tuple(panel.annotations),
                panel.undo_action.isEnabled(),
            )
        )
    )
    assert not panel.open(attempted)
    assert changes == [(None, None, None, (), False)]
    assert panel.annotation_document.source is None
    assert panel.view.annotations == ()
    assert panel.view.highlighted is panel.view.annotation_focus is None
    assert not panel.undo() and not panel.redo()
    assert panel.path == attempted
    attempted.write_bytes(wav.read_bytes())
    assert panel.reload()
    assert panel.sound is not None and not panel.annotations
    assert wav.with_name("rec.wav.annot.json").read_bytes() == original


def test_frame_at_uses_view_coordinates_without_rounding_or_clipping(window):
    view = window.panel.view
    view.set_view(12000, 60001)
    plot = view._plot_rect()
    assert view.frame_at(plot.center().x()) == pytest.approx(36000.5)
    assert view.frame_at(plot.left() - 1) < view.start
    assert view.frame_at(plot.right() + 1) > view.stop


def test_a_sound_that_is_given_is_shown_and_left_open(app, wav):
    with open_sound(wav) as sound:
        closing = _CountsClosing(sound)
        window = BrowserWindow(sound)
        panel = window.panel
        assert panel.sound is sound and panel.path is None
        assert window.windowTitle().startswith("rec.wav")
        assert panel.view.finish()
        assert panel.view._picture is not None
        # What measures and what saves read from it too.
        panel.view.select(1000, 2000)
        assert panel.info.finish()
        assert "Peak frequency" in panel.info.text()
        target = wav.with_name("part.wav")
        assert panel.save_selection(target)
        assert panel.finish_saving()
        with open_sound(target) as part:
            assert part.nframes == 1000
            assert (part.read_frames(0, 1000) == sound.read_frames(1000, 1000)).all()
        window.close()
        assert closing.closed == 0
        assert sound.read_frames(0, 10).shape[0] == 10  # still open


def test_a_sound_of_several_files_is_browsed(app, make_wav):
    from sound import AudioFile, SegmentedSound

    a = make_wav("a.wav", ramp(48000, 1))
    b = make_wav("b.wav", ramp(48000, 1))
    sound = SegmentedSound([AudioFile(a), AudioFile(b)])
    window = BrowserWindow(sound, title="two files")
    assert window.windowTitle().startswith("two files")
    assert window.panel.view.finish()
    assert window.panel.view.stop == sound.nframes
    assert window.panel.source.save_stem.name == "sound"  # it has no file
    window.close()
    sound.close()


def test_browse_returns_the_window_or_waits_for_it(app, wav):
    from PySide6.QtCore import QTimer

    import soundexplorer
    from soundexplorer import browser

    with open_sound(wav) as sound:
        window = soundexplorer.browse(sound, block=False)
        assert window in browser._open_windows and window.isVisible()
        assert sound.browse(block=False).panel.sound is sound  # the method too
        for other in list(browser._open_windows):
            other.close()
        assert not browser._open_windows

        # Waiting ends when the window is closed.
        QTimer.singleShot(50, lambda: next(iter(browser._open_windows)).close())
        assert soundexplorer.browse(wav, block=True) is None
        assert not browser._open_windows

    with pytest.raises(FileNotFoundError):
        soundexplorer.browse(wav.with_name("absent.wav"), block=False)


def test_browse_says_so_without_a_display(wav, monkeypatch):
    from soundexplorer import browser

    monkeypatch.setattr(browser.QApplication, "instance", lambda: None)
    monkeypatch.setattr(browser.sys, "platform", "linux")
    for name in ("QT_QPA_PLATFORM", "DISPLAY", "WAYLAND_DISPLAY"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(RuntimeError, match="no display"):
        browser.browse(wav)


def test_a_sound_that_is_given_is_played_and_left_open(app, wav):
    if QMediaDevices.defaultAudioOutput().isNull():
        pytest.skip("no audio output")
    with open_sound(wav) as sound:
        closing = _CountsClosing(sound)
        window = BrowserWindow(sound)
        panel, view, player = window.panel, window.panel.view, window.panel.player
        player.volume = 0.0  # nobody needs to hear the tests
        assert panel.play_action.isEnabled()
        view.select(24000, 36000)  # a quarter of a second
        panel.toggle_play()
        assert player.active, player.error
        # It is read from the sound itself, not from one opened for playing.
        assert player.feed.sound is sound and panel._play_sound is sound
        assert player.feed.pieces == [(24000, 36000)]

        seen = []
        deadline = time.monotonic() + 10
        while player.active and time.monotonic() < deadline:
            app.processEvents()
            seen.append(view.playhead)
            time.sleep(0.005)
        assert not player.active and not player.error
        places = [frame for frame in seen if frame is not None]
        assert places and 24000 <= places[0] and places[-1] > 30000

        # Stopped halfway by closing the window: the sound is still not closed.
        panel.toggle_play()
        assert player.active, player.error
        window.close()
        assert not player.active and panel._play_sound is None
        assert closing.closed == 0
        assert sound.read_frames(0, 10).shape[0] == 10


# --- guides at the pointer --------------------------------------------------


def move_pointer(view, x, y):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent

    view.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(x, y),
            view.mapToGlobal(QPointF(x, y)),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def test_guides_say_frequency_and_level_at_the_pointer(window, app):
    window.panel.show_channels([0])
    assert window.panel.view.finish()
    panel, view = window.panel, window.panel.view
    plot = view._plot_rect()
    x, y = view._x_of(48128), view._y_of(3000)
    assert not view.settings.guides
    move_pointer(view, x, y)
    assert not view._guides()
    without = window.grab().toImage()

    panel.guides.setChecked(True)
    assert view.settings.guides
    # The left channel is a sine of 3 kHz at 16000 of 32768.
    tone = 20 * np.log10(16000 / 32768)
    ((at_y, box, text),) = view._guides()
    assert at_y == pytest.approx(y)
    assert text == f"3.00 kHz · {tone:.1f} dB" == "3.00 kHz · -6.2 dB"
    assert plot.contains(box)
    assert view.level_at(48128, 3000, 0) == pytest.approx(tone, abs=0.05)
    assert view.level_at(48128, 12000, 0) < -60  # where there is no sound
    assert view.level_at(48128, 12000, 1) is None  # a channel that is not shown
    assert view.level_at(96001, 3000, 0) is None  # after the end
    app.processEvents()
    assert window.grab().toImage() != without

    # Near the right and the top there is still room for what is written.
    move_pointer(view, plot.right() - 2, plot.top() + 2)
    assert plot.contains(view._guides()[0].box)
    # The frequency label only appears over the spectrogram.
    move_pointer(view, x, view._wave_rect().center().y())
    assert not view._guides()
    move_pointer(view, x, y)
    view.leaveEvent(None)
    assert not view._guides()


def test_guides_compare_both_channels_at_the_same_time_and_frequency(window, app):
    panel, view = window.panel, window.panel.view
    panel.guides.setChecked(True)
    x = view._x_of(48128)
    move_pointer(view, x, view._y_of(12000, 1))
    left, right = view._guides()
    assert right.text == "12.00 kHz · -6.2 dB"
    assert left.text.startswith("12.00 kHz · ")
    assert float(left.text.split(" · ")[1].removesuffix(" dB")) < -60
    for lane, guide in enumerate((left, right)):
        assert guide.y == pytest.approx(view._y_of(12000, lane))
        assert view._plot_rect(lane).contains(guide.box)

    # Moving to the other lane at the same frequency preserves both readings.
    move_pointer(view, x, view._y_of(12000, 0))
    assert view._guides() == [left, right]
    with patch.object(view, "update") as update:
        move_pointer(view, x, view._wave_rect(0).center().y())
        assert not view._guides()
        for guide in (left, right):
            update.assert_any_call(0, int(guide.y) - 2, view.width(), 5)
            update.assert_any_call(guide.box.toAlignedRect().adjusted(-2, -2, 2, 2))

    panel.show_channels([1])
    assert view.finish()
    move_pointer(view, x, view._y_of(12000))
    (only,) = view._guides()
    assert only.text == right.text


def test_guides_give_a_calibrated_level_for_a_channel_with_scale_and_unit(app, wav):
    from sound import Channel, write_sidecar

    # A full-scale sample is 2 Pa on the left; the right says nothing.
    sidecar = write_sidecar(wav, channels=[Channel("mic", 2.0, "Pa"), "other"])
    window = BrowserWindow(sidecar)
    panel, view = window.panel, window.panel.view
    window.show()
    panel.show_channels([0, 1])
    assert view.finish()
    panel.guides.setChecked(True)

    # A sine of 16000/32768 of 2 Pa: 0.977 Pa, 0.691 Pa RMS, 90.8 dB SPL.
    spl = 20 * np.log10(16000 / 32768 * 2 / np.sqrt(2) / 20e-6)
    calibration = view.calibration(0)
    assert calibration.reference == "20 µPa"
    assert view.level_at(48128, 3000, 0) + calibration.offset == pytest.approx(
        spl, abs=0.05
    )
    x = view._x_of(48128)
    move_pointer(view, x, view._y_of(3000, 0))
    assert view._guides()[0].text == f"3.00 kHz · {spl:.1f} dB re 20 µPa"
    assert view._guides()[0].text == "3.00 kHz · 90.8 dB re 20 µPa"
    # The channel that says nothing is relative to full scale, as before.
    assert view.calibration(1) is None
    move_pointer(view, x, view._y_of(12000, 1))
    left, right = view._guides()
    assert left.text.endswith("dB re 20 µPa")
    assert right.text == "12.00 kHz · -6.2 dB"
    window.close()


def test_calibration_is_relative_to_one_of_any_other_unit(app, wav):
    from sound import Channel, write_sidecar

    sidecar = write_sidecar(
        wav, channels=[Channel("hydrophone", 2e6, "µPa"), Channel("x", 3.0, None)]
    )
    window = BrowserWindow(sidecar)
    view = window.panel.view
    calibration = view.calibration(0)
    assert calibration.reference == "1 µPa"
    assert calibration.offset == pytest.approx(20 * np.log10(2e6 / np.sqrt(2)))
    assert view.calibration(1) is None  # a scale of nothing that is named
    assert view.calibration(7) is None
    window.close()


def top_colour(view, channel):
    """Which of the 256 colours is the highest in the picture of ``channel``."""
    from soundexplorer._render import _COLORMAPS

    colors = _COLORMAPS[view.settings.colormap].colors
    index = {int(c): i for i, c in enumerate(colors)}
    picture = view._pictures[channel]
    return max(index[int(c)] for c in np.unique(picture.pixels[:, picture.available]))


@pytest.fixture
def calibrated(app, wav):
    """Both channels hold a sine as large; the second mic is 20 dB less sensitive."""
    from sound import Channel, write_sidecar

    sidecar = write_sidecar(
        wav, channels=[Channel("near", 0.2, "Pa"), Channel("far", 2.0, "Pa")]
    )
    window = BrowserWindow(sidecar)
    window.show()
    window.panel.show_channels([0, 1])
    assert window.panel.view.finish()
    yield window
    window.close()


def test_saving_a_calibrated_selection_reports_both_files(calibrated, tmp_path):
    panel = calibrated.panel
    panel.view.select(1000, 2000)
    target = tmp_path / "part.wav"
    saved = []
    panel.saved.connect(saved.append)
    assert panel.save_selection(target) and panel.finish_saving()
    assert saved == [target]
    assert "part.wav and part.sound.yaml" in panel.status.text()
    with open_sound(tmp_path / "part.sound.yaml") as part:
        assert part.channels == panel.sound.channels
        assert part.nframes == 1000


def test_colours_and_oscillograms_are_to_the_scale_of_what_was_measured(calibrated):
    panel, view = calibrated.panel, calibrated.panel.view
    # Following the view: the highest colour is the highest level measured,
    # which is in the second channel; the first is 20 dB of 70 below it.
    assert top_colour(view, 1) == 255
    assert top_colour(view, 0) == pytest.approx(255 * 50 / 70, abs=2)
    # The oscillograms too: the first is drawn a tenth as high.
    assert view._pictures[1].amplitude == pytest.approx(16000 / 32768, rel=1e-3)
    assert view._pictures[0].amplitude == pytest.approx(160000 / 32768, rel=1e-3)
    assert view._wave_label(0) == view._wave_label(1) == "0.98 Pa"

    # Fixed: from 0 to 100 dB re 20 µPa; the sines are 70.8 and 90.8 dB.
    panel.auto_levels.setCurrentIndex(panel.auto_levels.findData(False))
    assert view.settings.db_high_calibrated == 100
    assert top_colour(view, 0) == pytest.approx(255 * 0.708, abs=2)
    assert top_colour(view, 1) == pytest.approx(255 * 0.908, abs=2)
    form = panel._levels_form
    assert form.isRowVisible(panel.db_high_calibrated)
    assert not form.isRowVisible(panel.db_high)  # no channel is without
    panel.db_high_calibrated.setValue(70)
    assert top_colour(view, 0) == top_colour(view, 1) == 255
    assert panel.db_low_calibrated.maximum() == 65


def test_a_channel_without_calibration_keeps_its_own_scale(app, wav):
    from sound import Channel, write_sidecar

    sidecar = write_sidecar(wav, channels=[Channel("mic", 2.0, "Pa"), "other"])
    window = BrowserWindow(sidecar)
    window.show()
    panel, view = window.panel, window.panel.view
    panel.show_channels([0, 1])
    assert view.finish()
    assert top_colour(view, 0) == top_colour(view, 1) == 255  # each its own
    assert (view._wave_label(0), view._wave_label(1)) == ("0.98 Pa", "-6 dB")
    panel.auto_levels.setCurrentIndex(panel.auto_levels.findData(False))
    form = panel._levels_form
    assert form.isRowVisible(panel.db_high) and form.isRowVisible(
        panel.db_high_calibrated
    )
    window.close()
    # A recording that says nothing is shown as it always was.
    window = BrowserWindow(wav)
    panel, form = window.panel, window.panel._levels_form
    panel.auto_levels.setCurrentIndex(panel.auto_levels.findData(False))
    assert form.isRowVisible(panel.db_high)
    assert not form.isRowVisible(panel.db_high_calibrated)
    window.close()


def test_selection_measurements_are_of_what_was_measured(calibrated):
    panel, view = calibrated.panel, calibrated.panel.view
    view.select(0, 96000)
    assert panel.info.finish()
    near, far = panel.info.text().splitlines()[1:]
    assert near.startswith("near: Peak frequency 3.00 kHz · level 70.8 dB re 20 µPa")
    assert near.endswith("largest sample 0.0977 Pa")
    assert "level 90.8 dB re 20 µPa" in far and far.endswith("largest sample 0.977 Pa")


def test_a_long_calibrated_amount_is_not_cut_off_beside_the_oscillogram(app, wav):
    from sound import Channel, write_sidecar

    sidecar = write_sidecar(wav, channels=[Channel("hydrophone", 2e6, "µPa"), "x"])
    window = BrowserWindow(sidecar)
    try:
        window.show()
        view = window.panel.view
        assert view.finish()
        label, picture = view._wave_label(0), view._pictures[0]
        assert label == "9.8e+05 µPa"
        # The 44-pixel label area fits the number in some system fonts only.
        with patch.object(view, "fontMetrics") as font_metrics:
            metrics = font_metrics.return_value
            metrics.lineSpacing.return_value = 16
            metrics.horizontalAdvance.side_effect = lambda text: 6 * len(text)
            assert view._fitted_wave_label("0.98 Pa", picture, 16) == "0.98 Pa"
            assert view._fitted_wave_label(label, picture, 32) == "9.8e+05\nµPa"
            assert view._fitted_wave_label(label, picture, 31) == "-6 dB"
            # A wider font cannot fit even the number on its own line.
            metrics.horizontalAdvance.side_effect = lambda text: 7 * len(text)
            assert view._fitted_wave_label(label, picture, 60) == "-6 dB"
    finally:
        window.close()


# --- annotations -------------------------------------------------------------


def test_song_review_preview_shows_band_boundaries_and_timing_strip(window):
    view = window.panel.view
    view.annotation_focus = "song"
    view.set_preview([Selection(24000, 48000, 4000, 8000)], view.channels[0])
    plot = view._plot_rect()
    image = QImage(view.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        view._paint_preview(painter, plot, 0)

    x = round(view._x_of(36000))
    y = round(view._y_of(6000))
    fill = image.pixelColor(x, y)
    assert 0 < fill.alpha() < 255
    assert fill.blue() > fill.green() > fill.red()
    assert image.pixelColor(x, round(view._y_of(2000))).alpha() == 0
    for frame in (24000, 48000):
        edge = int(view._x_of(frame))
        assert image.pixelColor(edge, y).alpha() > fill.alpha()
    assert image.pixelColor(x, round(plot.bottom() - 6)).alpha() > fill.alpha()


def test_a_selection_is_kept_as_an_annotation_beside_the_recording(window, wav, app):
    from sound import Annotation, read_annotation_file, read_annotations

    panel, view = window.panel, window.panel.view
    file = wav.with_name("rec.wav.annot.json")
    assert panel.annotations_file == file and not file.exists()
    assert not panel.annotate_action.isEnabled()  # nothing is selected
    before = window.grab().toImage()

    view.select(24000.4, 35999.2, 2000, 4000)
    assert panel.annotate_action.isEnabled()
    assert panel.annotate(" song ", "a note")
    view.select(1000, 2000)  # of all frequencies, and earlier
    assert panel.annotate("tick")
    saved = read_annotation_file(file, sound=panel.sound)
    assert saved.compare_source(panel.sound).status == "match"
    tick, song = saved.annotations
    assert tick.id and song.id and tick.id != song.id
    assert (
        read_annotations(file)
        == panel.annotations
        == [
            Annotation(1000, 2000, label="tick", id=tick.id),
            Annotation(
                24000,
                36000,
                2000 / 48000,
                4000 / 48000,
                None,
                "song",
                "a note",
                id=song.id,
            ),
        ]
    )
    assert view.annotations == tuple(panel.annotations)

    # They are drawn, unless the settings say not to.
    view.clear_selection()
    app.processEvents()
    drawn = window.grab().toImage()
    assert drawn != before
    panel.annotations_shown.setChecked(False)
    app.processEvents()
    assert not view.settings.annotations and window.grab().toImage() == before
    assert view.annotation_at(view._x_of(30000), view._y_of(3000)) is None
    panel.annotations_shown.setChecked(True)

    # Pointed at: the song between its frequencies, the tick at any.
    assert view.annotation_at(view._x_of(30000), view._y_of(3000)) == 1
    assert view.annotation_at(view._x_of(30000), view._y_of(10000)) is None
    assert view.annotation_at(view._x_of(1500), view._y_of(10000)) == 0
    panel.select_annotation(1)
    assert view.selection == Selection(24000, 36000, 2000, 4000)
    panel.select_annotation(0)
    assert view.selection == Selection(1000, 2000, 0, 24000)
    assert panel.remove_annotation(0) and not panel.remove_annotation(5)
    assert [a.label for a in read_annotations(file)] == ["song"]


def test_annotations_are_shown_when_a_recording_is_opened(app, wav):
    from sound import Annotation, write_annotations

    file = wav.with_name("rec.wav.annot.json")
    write_annotations(file, [Annotation(100, 200, label="a", channel=1)])
    window = BrowserWindow(wav)
    window.show()
    panel, view = window.panel, window.panel.view
    assert [a.label for a in panel.annotations] == ["a"]
    # Of the second channel only: not drawn in the first.
    assert view.annotation_at(view._x_of(150), view._y_of(5000)) is None
    panel.show_channels([0, 1])
    assert view.annotation_at(view._x_of(150), view._y_of(5000, 1)) == 0
    assert view.annotation_at(view._x_of(150), view._y_of(5000, 0)) is None
    panel.show_message("gone")
    assert panel.annotations == [] and panel.annotations_file is None
    window.close()


def test_annotations_that_cannot_be_read_are_not_written_over(app, wav):
    file = wav.with_name("rec.wav.annot.json")
    broken = (
        '{"format": "sound-annotations", "version": 1,\n'
        ' "annotations": [{"start_frame": 5, "stop_frame": 2}]}\n'
    )
    file.write_text(broken, encoding="utf-8")
    window = BrowserWindow(wav)
    window.show()
    panel = window.panel
    assert panel.view.finish()
    assert "Annotations cannot be read" in panel.status.text()
    assert "annotation 1" in panel.status.text()
    panel.view.select(1000, 2000)
    assert not panel.annotate_action.isEnabled() and not panel.annotate("x")
    assert file.read_text(encoding="utf-8") == broken
    window.close()


def test_the_dialog_offers_the_labels_used_before(window, app, monkeypatch):
    panel, view = window.panel, window.panel.view
    view.select(1000, 2000)
    panel.annotate("song")
    panel.annotate("call")
    seen = {}

    def accept(dialog):
        label = dialog.findChild(QComboBox)
        seen["offered"] = [label.itemText(i) for i in range(label.count())]
        label.setCurrentText("alarm")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", accept)
    view.select(3000, 4000)
    panel.annotate_action.trigger()
    assert set(seen["offered"]) == {"song", "call"}
    assert [a.label for a in panel.annotations] == ["song", "call", "alarm"]


def test_label_and_note_of_an_annotation_are_edited(app, wav, monkeypatch):
    from sound import Annotation, read_annotations, write_annotations

    file = wav.with_name("rec.wav.annot.json")
    write_annotations(
        file,
        [
            Annotation(
                100,
                200,
                0.1,
                0.2,
                1,
                "song",
                "first",
                id="bird",
                usermetadata={"species": "Parus major"},
            ),
            Annotation(300, 400, label="call"),
        ],
    )
    window = BrowserWindow(wav)
    panel = window.panel
    assert panel.edit_annotation(0, " alarm ", "second") and not panel.edit_annotation(
        9, "x", ""
    )
    edited, other = read_annotations(file)
    assert edited == Annotation(
        100,
        200,
        0.1,
        0.2,
        1,
        "alarm",
        "second",
        id="bird",
        usermetadata={"species": "Parus major"},
    )
    assert edited.usermetadata == {"species": "Parus major"} and other.label == "call"

    # The dialog starts from what it is, and offers the other labels.
    seen = {}

    def accept(dialog):
        label = dialog.findChild(QComboBox)
        seen.update(title=dialog.windowTitle(), label=label.currentText())
        seen["offered"] = {label.itemText(i) for i in range(label.count())}
        label.setCurrentText("song")
        return seen.get("answer", QDialog.DialogCode.Accepted)

    monkeypatch.setattr(QDialog, "exec", accept)
    panel.choose_edit(0)
    assert seen["title"] == "Edit annotation" and seen["label"] == "alarm"
    assert seen["offered"] == {"alarm", "call"}
    assert [a.label for a in read_annotations(file)] == ["song", "call"]
    assert read_annotations(file)[0].note == "second"
    # Cancelled: nothing is written.
    seen["answer"] = QDialog.DialogCode.Rejected
    write_annotations(file, panel.annotations)
    stamp = file.stat().st_mtime_ns
    panel.choose_edit(1)
    assert file.stat().st_mtime_ns == stamp and panel.annotations[1].label == "call"
    window.close()


def test_annotations_are_exported_for_raven(window, wav, monkeypatch):
    panel, view = window.panel, window.panel.view
    assert not panel.raven_action.isEnabled()  # there are none yet
    view.select(24000, 36000, 3000, 6000)
    panel.annotate("song", "a note")
    assert panel.raven_action.isEnabled()
    asked = {}

    def where(parent, title, suggestion, *rest):
        asked["suggestion"] = suggestion
        return suggestion, ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", where)
    panel.raven_action.trigger()
    target = wav.with_name("rec.Table.1.selections.txt")
    assert asked["suggestion"] == str(target)
    header, row = (line.split("\t") for line in target.read_text("utf-8").splitlines())
    assert header[:3] == ["Selection", "View", "Channel"]
    assert row[:9] == [
        "1",
        "Spectrogram 1",
        "1",
        "0.500000000",
        "0.750000000",
        "3000.000",
        "6000.000",
        "song",
        "a note",
    ]
    assert "Exported 1 annotation to rec.Table.1.selections.txt" in panel.status.text()


# --- annotations made elsewhere, and what tools get of the panel -------------


def _structured(wav):
    """A song with two syllables, as a program that knows levels writes them."""
    from sound import Annotation, AnnotationFile, write_annotations

    settings = {"threshold_db": 9.0, "hop": 32}
    annotations = [
        Annotation(10000, 30000, 0.04, 0.1, id="s1", level="song", label="1"),
        Annotation(
            12000,
            15000,
            0.05,
            0.08,
            id="y1",
            level="syllable",
            parent="s1",
            label="A",
            flags="shifted overlapped",
            extensions={"lab": {"edges": "snap", "snap": settings}},
            note="clear",
        ),
        Annotation(20000, 23000, 0.05, 0.08, id="y2", level="syllable", parent="s1"),
        Annotation(40000, 42000, id="n1", level="noise"),
    ]
    file = wav.with_name("rec.wav.annot.json")

    write_annotations(
        file,
        AnnotationFile(
            annotations, extensions={"lab": settings}, usermetadata={"made_by": "lab"}
        ),
    )
    return file, annotations, settings


def test_levels_and_parts_are_shown_as_the_annotations_say(app, wav):
    file, annotations, _ = _structured(wav)
    window = BrowserWindow(wav)
    window.show()
    view = window.panel.view
    # What others are parts of is a span, whatever its level is called.
    assert [view._is_span(a) for a in view.annotations] == [True, False, False, False]
    assert view.describe_annotation(0) == "song “1” · 2 parts"
    assert view.describe_annotation(1) == (
        "syllable “A” · part of song “1” · overlapped, shifted · clear"
    )
    assert view.describe_annotation(2) == "syllable · part of song “1”"
    assert view.describe_annotation(3) == "noise"
    assert view.describe_annotation(9) == ""
    # Removing a parent would leave dangling links.
    assert not window.panel.remove_annotation(0)
    assert window.panel.annotations == annotations
    # Pointing at one says what it is.
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip

    at = QPoint(round(view._x_of(21000)), round(view._y_of(3000)))
    help_event = QHelpEvent(QEvent.Type.ToolTip, at, view.mapToGlobal(at))
    assert view.event(help_event) and help_event.isAccepted()
    assert QToolTip.text() == view.describe_annotation(2)
    nowhere = QPoint(round(view._x_of(46000)), round(view._y_of(3000)))
    help_event = QHelpEvent(QEvent.Type.ToolTip, nowhere, view.mapToGlobal(nowhere))
    assert view.event(help_event) and not help_event.isAccepted()
    # A program that knows the levels can say how they are drawn.
    view.set_levels(span={"noise"})
    assert [view._is_span(a) for a in view.annotations] == [True, False, False, True]
    window.close()


def test_what_another_program_keeps_in_the_file_stays_there(app, wav):
    """Annotating in the browser leaves settings and structure as they were."""
    import json

    from sound import read_annotation_file

    file, annotations, settings = _structured(wav)
    window = BrowserWindow(wav)
    panel = window.panel
    assert panel.annotation_document.extensions["lab"] == settings
    assert "Unbound annotations" in panel.status.text()
    panel.view.select(1000, 2000)
    assert panel.annotate("tick")
    assert panel.edit_annotation(2, "B", "relabelled")
    read = read_annotation_file(file)
    assert read.extensions["lab"] == settings and read.usermetadata == {
        "made_by": "lab"
    }
    assert json.loads(file.read_text())["extensions"]["lab"] == settings
    assert read.source is None
    kept = {a.id: a for a in read.annotations}
    assert kept["y1"] == dataclasses.replace(
        annotations[1], label="B", note="relabelled"
    )
    assert (
        kept["y1"].extensions["lab"]["snap"] == settings and kept["y1"].parent == "s1"
    )
    assert kept["s1"] == annotations[0] and read.annotations[0].label == "tick"
    window.close()


def test_settings_of_a_tool_are_kept_in_the_annotations_file(app, wav, monkeypatch):
    from sound import (
        Annotation,
        AnnotationFile,
        read_annotation_file,
        write_annotations,
    )

    file = wav.with_name("rec.wav.annot.json")
    window = BrowserWindow(wav)
    panel = window.panel
    told = []
    panel.annotation_settings_changed.connect(lambda: told.append(1))
    assert panel.annotation_settings is None
    given = {"hop": 32}
    assert panel.set_annotation_settings(given)
    given["hop"] = 64  # what was given is not what is kept
    assert panel.annotation_settings == {"hop": 32} and told == [1]
    assert read_annotation_file(file).extensions["settings"] == {"hop": 32}
    # Not a change that is undone; written back with the annotations.
    assert not panel.undo()
    assert panel.store_annotations([Annotation(0, 10)])
    assert read_annotation_file(file).extensions["settings"] == {"hop": 32}
    assert panel.set_annotation_settings(None)
    assert "settings" not in read_annotation_file(file).extensions
    # What JSON does not hold is not written, and not kept.
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warned.append(a[2]))
    assert not panel.set_annotation_settings({"hop": {1, 2}})
    assert warned and panel.annotation_settings is None
    window.close()

    # A tool that cannot work with a file has it left alone.

    write_annotations(
        file, AnnotationFile((Annotation(0, 10),), extensions={"settings": {"loud": 3}})
    )
    text = file.read_text()
    window = BrowserWindow(wav)
    panel = window.panel
    assert len(panel.annotations) == 1 and not panel.annotations_error
    panel.refuse_annotations("not mine")
    assert panel.annotations == [] and panel.view.annotations == ()
    assert "Annotations cannot be read: not mine" in panel.status.text()
    assert not panel.store_annotations([Annotation(0, 5)])
    assert not panel.set_annotation_settings({"hop": 32})
    panel.view.select(1000, 2000)
    assert not panel.annotate_action.isEnabled()
    assert file.read_text() == text
    window.close()


def test_a_tool_has_room_in_the_panel(app, wav, tmp_path):
    from PySide6.QtWidgets import QGroupBox, QLabel

    window = BrowserWindow(wav)
    window.show()
    panel = window.panel
    said = ["marking"]
    panel.add_status(lambda: said[0])
    assert panel.status.text().startswith("marking · ")
    said[0] = ""
    panel.refresh_status()
    assert not panel.status.text().startswith("marking") and "·  ·" not in (
        panel.status.text()
    )
    strip, box = QLabel("exemplars"), QGroupBox("A tool with a rather long name")
    box.setMinimumWidth(panel.settings_panel.minimumWidth() + 80)
    panel.add_below_view(strip)
    panel.add_settings(box)
    panel.settings_action.setChecked(True)
    app.processEvents()
    assert strip.isVisible() and box.isVisible()
    assert panel.splitter.geometry().bottom() < strip.geometry().top()
    assert strip.geometry().bottom() <= panel.status.geometry().top()
    assert panel.settings_panel.minimumWidth() >= box.minimumWidth()
    # What lasts between sessions is the tool's to use, and it is told when.
    told = []
    panel.restored.connect(lambda: told.append(panel.store))
    panel.settings_changed.connect(lambda: told.append("settings"))
    assert panel.store is None
    store = QSettings(str(tmp_path / "browser.ini"), QSettings.Format.IniFormat)
    panel.restore(store)
    assert told[-1] is store and panel.store is store
    panel.db_range.setValue(panel.db_range.value() + 5)
    assert told[-1] == "settings"
    assert colormap_colors(panel.view.settings.colormap).shape == (256,)
    window.close()


def test_options_are_taken_out_of_the_command(app):
    assert take_options(["b", "--variant", "hanna", "rec.wav"]) == (
        ["b", "rec.wav"],
        {"variant": "hanna"},
    )
    assert take_options(["b", "--variant=x", "--other", "y"]) == (
        ["b", "--other", "y"],
        {"variant": "x"},
    )
    assert take_options(["b", "--variant"]) == (["b", "--variant"], {})
    # The browser alone has no annotation mode: that is the lab's.
    window = BrowserWindow()
    assert not hasattr(window.panel, "annotator")
    assert [a.text() for a in window.annotate_menu.actions() if a.text()] == [
        "&Annotate selection…",
        "Import Olympus index marks…",
        "Export annotations for &Raven…",
        "&Undo",
        "&Redo",
    ]
    window.close()


def test_point_annotations_keep_their_positions_and_ids(window, wav, monkeypatch):
    from sound import read_annotation_file

    panel = window.panel
    view = panel.view
    view.select(12000, 24000)
    assert panel.annotate("interval")
    assert panel.annotate_point(12000.2, "start")
    assert panel.annotate_point(panel.sound.nframes, "end")
    assert not panel.annotate_point(panel.sound.nframes + 1)
    first, interval, last = panel.annotations
    assert first.start == interval.start == 12000 and first.is_point
    assert last.is_point and last.start == 96000
    assert not window.grab().isNull()
    assert view.annotation_at(view._x_of(12000), view._y_of(5000)) == 0
    assert view.annotation_at(view._x_of(96000), view._y_of(5000)) == 2
    assert "point at frame 96000" in view.describe_annotation(2)
    assert panel.edit_annotation(0, "onset", "marker")
    assert panel.undo() and panel.annotations[0] == first
    assert panel.redo()
    saved = read_annotation_file(wav.with_name("rec.wav.annot.json"), sound=panel.sound)
    assert saved.annotations[0] == dataclasses.replace(
        first, label="onset", note="marker"
    )

    # Raven cannot represent points. Do not truncate an existing table.
    target = wav.with_suffix(".txt")
    target.write_text("unchanged", encoding="utf-8")
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warned.append(a[2]))
    assert not panel.export_raven(target)
    assert "point" in warned[0] and target.read_text(encoding="utf-8") == "unchanged"


def test_annotation_source_from_an_open_sidecar_and_variant(app, wav):
    from sound import read_annotation_file, write_sidecar

    sidecar = write_sidecar(wav, samplerate=47999.5)
    with open_sound(sidecar) as sound:
        window = BrowserWindow()
        panel = window.panel
        panel.variant = "joan"
        panel.show_sound(sound)
        assert panel.annotations_file == wav.with_name("rec.sound.yaml.joan.annot.json")
        assert panel.annotate_point(42, "mark")
        document = read_annotation_file(panel.annotations_file, sound=sound)
        assert document.source.path == sidecar
        assert not wav.with_name("rec.wav.joan.annot.json").exists()
        window.close()


def test_annotation_edits_preserve_compatible_source_and_extensions(app, wav):
    from sound import (
        Annotation,
        AnnotationFile,
        annotations_path,
        read_annotation_file,
        write_sidecar,
    )

    sidecar = write_sidecar(wav, samplerate=47999.5)
    path = annotations_path(sidecar)
    item = Annotation(0, 100, annotator="Joan", extensions={"other": {"score": 3}})
    with open_sound(wav) as audio:
        original = AnnotationFile.from_sound(
            audio,
            [item],
            usermetadata={"site": "A"},
            extensions={"other": {"items": [1]}},
        )
        original.write(path)
    window = BrowserWindow(sidecar)
    panel = window.panel
    assert "compatible source" in panel.status.text()
    assert panel.edit_annotation(0, "new", "")
    assert panel.set_annotation_extension("example", {"v": 2})
    assert panel.undo()
    kept = read_annotation_file(path)
    assert kept.annotations == original.annotations and kept.source == original.source
    assert kept.usermetadata == original.usermetadata
    assert kept.extensions == {"other": {"items": [1]}, "example": {"v": 2}}
    assert panel.redo()
    assert panel.set_annotation_extension("example", None)
    assert read_annotation_file(path) == original.replace(item.id, label="new")
    window.close()


def test_annotations_for_reordered_files_are_protected(app, wav):
    from sound import Annotation, AnnotationFile, annotations_path, write_sidecar

    other = wav.with_name("other.wav")
    other.write_bytes(wav.read_bytes())
    sidecar = write_sidecar([wav, other])
    path = annotations_path(sidecar)
    with open_sound(sidecar) as audio:
        AnnotationFile.from_sound(audio, [Annotation(5, 10)]).write(path)
    before = path.read_bytes()
    write_sidecar([other, wav], sidecar, overwrite=True)
    window = BrowserWindow(sidecar)
    panel = window.panel
    assert "layout changed" in panel.annotations_error
    assert not panel.annotations and not panel.annotate_point(5)
    assert not panel.set_annotation_extension("tool", {"v": 1})
    assert path.read_bytes() == before
    window.close()


def test_failed_annotation_save_leaves_document_and_history(window, monkeypatch):
    from sound import AnnotationFile

    panel = window.panel
    assert panel.annotate_point(0)
    before = panel.annotation_document
    warned = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warned.append(a[2]))

    def fail(*args):
        raise OSError("no space")

    with monkeypatch.context() as patch:
        patch.setattr(AnnotationFile, "write", fail)
        assert not panel.edit_annotation(0, "new", "")
        assert not panel.undo()
        assert panel.annotation_document == before
        assert tuple(panel.annotations) == before.annotations
        assert not panel.redo()
    assert len(warned) == 2
    assert panel.undo() and panel.annotations == []
    assert panel.redo() and panel.annotation_document == before


def test_annotation_point_from_context_menu(window, monkeypatch):
    from soundexplorer import _annotation_ui

    panel = window.panel
    view = panel.view
    click = QPoint(round(view._x_of(12000)), round(view._y_of(5000)))

    class PointMenu(_annotation_ui.QMenu):
        def exec(self, position):
            action = next(
                a for a in self.actions() if a.text() == "Annotate point here…"
            )
            action.trigger()

    monkeypatch.setattr(_annotation_ui, "QMenu", PointMenu)
    monkeypatch.setattr(
        _annotation_ui, "ask_annotation", lambda panel, title: ("event", "first")
    )
    view.customContextMenuRequested.emit(click)
    (point,) = panel.annotations
    assert point.start == round(view.frame_at(click.x())) and point.is_point
    assert (point.label, point.note) == ("event", "first")


@pytest.fixture
def external_panel(app, wav):
    panel = BrowserPanel(external_annotations=True)
    try:
        panel.resize(1000, 650)
        panel.show()
        assert panel.open(wav)
        app.processEvents()
        assert panel.view.finish()
        yield panel
    finally:
        panel.release()
        panel.close()


def test_external_mode_never_uses_adjacent_document(app, wav, monkeypatch):
    from sound import Annotation, annotations_path
    from soundexplorer import _panel

    adjacent = annotations_path(wav)
    adjacent.write_bytes(b"untouched")
    monkeypatch.setattr(
        _panel, "annotations_path", lambda *args: pytest.fail("looked up file")
    )
    panel = BrowserPanel(external_annotations=True)
    with open_sound(wav) as borrowed:
        try:
            with pytest.raises(RuntimeError):
                panel.set_external_annotations([])
            assert panel.open(wav)
            for show in (
                lambda: panel.show_sound(borrowed),
                lambda: panel.open(wav),
                panel.reload,
                panel.release,
            ):
                assert panel.sound is not None
                assert panel.annotations_file is None and not panel.annotations_error
                assert panel.annotations == []
                panel.set_external_annotations([Annotation(100, 200, id="a")])
                panel.highlight_annotation("a")
                panel.select_annotation(0)
                assert panel.view.selection == Selection(100, 200, 0, 24000)
                assert not panel.annotate_action.isEnabled()
                assert not panel.raven_action.isEnabled()
                assert not panel.store_annotations([])
                assert not panel.annotate("new")
                assert not panel.annotate_point(100)
                assert not panel.edit_annotation(0, "change", "")
                assert not panel.remove_annotation(0)
                assert not panel.set_annotation_extension("test", {"key": 1})
                assert not panel.undo() and not panel.redo()
                assert not panel.export_raven(adjacent)
                assert panel.annotations[0].id == "a"
                show()
                assert panel.view.annotations == () and panel.view.highlighted is None
        finally:
            panel.release()
    assert adjacent.read_bytes() == b"untouched"


def test_file_panel_rejects_external_annotations(window):
    with pytest.raises(RuntimeError):
        window.panel.set_external_annotations([])


def test_external_replacement_is_atomic_and_tracks_ids(external_panel, wav, make_wav):
    from sound import Annotation, AnnotationFile, annotations_path

    panel = external_panel
    a = Annotation(100, 200, id="call")
    b = Annotation(96000, id="end")
    items = [a, b]
    panel.set_external_annotations(items)
    items.clear()
    assert panel.annotations == [a, b]
    assert panel.highlight_annotation("end")
    assert panel.view.highlighted == 1
    changes = []
    panel.annotations_changed.connect(lambda: changes.append(panel.view.highlighted))
    document = AnnotationFile.from_sound(panel.sound, [b, a], usermetadata={"trial": 1})
    panel.set_external_annotations(document)
    assert changes == [0]
    other = make_wav("short.wav", np.zeros(400))
    with open_sound(other) as sound:
        incompatible = AnnotationFile.from_sound(sound, [a])
    for invalid in (
        incompatible,
        [a, a],
        [Annotation(96001)],
        [Annotation(10, channel=2)],
        [Annotation(10, parent="absent")],
    ):
        with pytest.raises(ValueError):
            panel.set_external_annotations(invalid)
        assert panel.annotation_document == document
        assert panel.view.annotations == (b, a)
        assert panel.view.highlighted == 0
    assert changes == [0]
    panel.set_external_annotations([a])
    assert changes == [0, None]
    assert panel.highlight_annotation("call")
    assert not panel.highlight_annotation("unknown")
    assert panel.view.highlighted is None
    panel.set_external_annotations([])
    assert not panel.annotations and not annotations_path(wav).exists()


def test_external_click_activates_visible_annotation_by_id(external_panel, monkeypatch):
    from sound import Annotation
    from soundexplorer import _annotation_ui

    panel, view = external_panel, external_panel.view
    panel.set_external_annotations(
        [
            Annotation(10000, 30000, id="call", channel=1, label="Call"),
            Annotation(20000, id="point", channel=1),
        ]
    )
    hits = []
    panel.annotation_activated.connect(hits.append)
    left = Qt.MouseButton.LeftButton
    call = QPoint(round(view._x_of(15000)), round(view._y_of(5000)))
    point = QPoint(round(view._x_of(20000)), call.y())
    QTest.mouseClick(view, left, pos=call)
    assert not hits
    panel.show_channels([1])
    QTest.mouseClick(view, left, pos=call)
    assert hits == ["call"] and view.highlighted == 0
    QTest.mouseClick(view, left, pos=point)
    assert hits == ["call", "point"] and view.highlighted == 1
    panel.highlight_annotation(None)
    assert view.selection is None and view.highlighted is None
    labels = []

    class Menu(_annotation_ui.QMenu):
        def exec(self, position):
            labels.extend(action.text() for action in self.actions())

    monkeypatch.setattr(_annotation_ui, "QMenu", Menu)
    view.customContextMenuRequested.emit(call)
    assert any(label.startswith("Select") for label in labels)
    assert not any(
        label.startswith(("Edit", "Remove", "&Annotate")) for label in labels
    )
    assert hits == ["call", "point"]


class _ConstantOverview:
    """An independent display provider whose output is unrelated to the audio."""

    def __init__(self, request):
        self.request = request
        self.picture = None

    def run(self, stop):
        if stop():
            return False
        # status() reports completion as soon as the picture is published.
        self.picture = self._make_picture()
        return True

    def _make_picture(self):
        from soundexplorer.overview import ChannelOverview, OverviewResult

        width = self.request.width
        power = np.full((width, len(self.request.frequencies)), 0.01)
        waveform = np.zeros(width)
        channel = ChannelOverview(power, power * 10, waveform, waveform)
        return OverviewResult(
            (channel,) * len(self.request.channels),
            np.ones(width, dtype=int),
            np.ones(width, dtype=bool),
        )

    def status(self):
        from soundexplorer.overview import OverviewStatus

        done = self.picture is not None
        return OverviewStatus(int(done), done, done, float(done), sampled=False)

    def result(self):
        return self.picture


def test_host_overview_changes_only_display_and_reuses_data(app, wav):
    requests = []

    def provider(request):
        requests.append(request)
        return _ConstantOverview(request)

    panel = BrowserPanel(overview_provider=provider)
    try:
        assert panel.open(wav)
        view = panel.view
        assert view.finish()
        assert requests[0].channels == (0, 1)
        assert view.level_at(48000, 3000, 0) == pytest.approx(-20)
        view.select(24000, 72000, 2000, 4000)
        assert panel.info.finish()
        assert "Peak frequency 3.00 kHz · level -6.2 dB" in panel.info.text()
        before = len(requests)
        view.apply(dataclasses.replace(view.settings, statistic="max"))
        assert view.level_at(48000, 3000, 0) == pytest.approx(-10)
        assert len(requests) == before
        panel.show_channels([0, 1])
        view.set_view(12000.25, 48000.75)
        view.apply(dataclasses.replace(view.settings, nfft=256, padding=2))
        assert view.finish()
        request = requests[-1]
        assert request.sound is panel.sound
        assert (request.start, request.stop) == (12000.25, 48000.75)
        assert request.channels == (0, 1)
        assert (request.nfft, request.padding) == (256, 2)
        assert view.level_at(24000, 6000, 1) == pytest.approx(-10)
    finally:
        panel.release()


def test_superseded_overview_cannot_publish_an_error(app, wav):
    import threading

    started = threading.Event()
    cancelled = threading.Event()

    class Slow(_ConstantOverview):
        def run(self, stop):
            started.set()
            deadline = time.monotonic() + 5
            while not stop() and time.monotonic() < deadline:
                time.sleep(0.001)
            if stop():
                cancelled.set()
            raise ValueError("obsolete result")

    def provider(request):
        return _ConstantOverview(request) if started.is_set() else Slow(request)

    panel = BrowserPanel(overview_provider=provider)
    try:
        assert panel.open(wav) and started.wait(2)
        panel.view.set_view(12000, 48000)
        assert panel.view.finish() and cancelled.is_set()
        assert "obsolete result" not in panel.view.describe()
        assert panel.view.level_at(20000, 3000, 0) == pytest.approx(-20)
    finally:
        panel.release()


def test_invalid_overview_is_reported_and_next_view_recovers(app, wav):
    class BadShape(_ConstantOverview):
        def result(self):
            return dataclasses.replace(self.picture, channels=())

    def provider(request):
        return BadShape(request) if request.start == 0 else _ConstantOverview(request)

    panel = BrowserPanel(overview_provider=provider)
    try:
        assert panel.open(wav)
        assert not panel.view.finish()
        assert "channel count" in panel.view.describe()
        assert panel.view.level_at(20000, 3000, 0) is None
        panel.view.set_view(12000, 48000)
        assert panel.view.finish()
        assert panel.view.level_at(20000, 3000, 0) == pytest.approx(-20)
    finally:
        panel.release()


@pytest.mark.parametrize("kind", ["recording", "sequence"])
def test_gap_and_intentional_silence_have_different_displays(app, make_wav, kind):
    from sound import AudioFile, SegmentedSound
    from soundexplorer._render import _COLORMAPS

    a = AudioFile(make_wav("first.wav", np.ones(48000)))
    b = AudioFile(make_wav("second.wav", np.ones(48000)))
    with SegmentedSound([a, b], [0, 96000], kind=kind) as sound:
        panel = BrowserPanel()
        view = panel.view
        try:
            panel.show_sound(sound)
            view.set_view(60000, 84000)
            assert view.finish()
            picture = view._picture
            gap = _COLORMAPS[view.settings.colormap].gap
            if kind == "recording":
                assert picture.gap.all() and not picture.available.any()
                assert np.all(picture.pixels == gap)
                assert view.level_at(72000, 3000, 0) is None
                assert view._wave_label(0) == ""
            else:
                assert not picture.gap.any() and picture.available.any()
                assert np.all(
                    picture.pixels[:, picture.available]
                    == _COLORMAPS[view.settings.colormap].colors[0]
                )
                assert view.level_at(72000, 3000, 0) == pytest.approx(-200)
        finally:
            panel.release()


def test_pointer_in_gap_within_a_populated_column(app, make_wav):
    from sound import AudioFile, SegmentedSound

    a = AudioFile(make_wav("first.wav", np.ones(48000)))
    b = AudioFile(make_wav("second.wav", np.ones(48000)))
    with SegmentedSound([a, b], [0, 48001]) as sound:
        panel = BrowserPanel(overview_provider=_ConstantOverview)
        try:
            panel.show_sound(sound)
            view = panel.view
            assert view.finish()
            assert view._picture.available.all()
            assert view.level_at(47999, 3000, 0) == pytest.approx(-20)
            assert view.level_at(48000, 3000, 0) is None
            assert view.level_at(48001, 3000, 0) == pytest.approx(-20)
        finally:
            panel.release()


def test_only_intermediate_overview_pictures_are_throttled(app, wav):
    from soundexplorer.overview import OverviewStatus

    class Preview(_ConstantOverview):
        version = 1

        def run(self, stop):
            return True

        def status(self):
            return OverviewStatus(
                self.version, True, self.version == 4, self.version / 4, sampled=True
            )

        def result(self):
            return self._make_picture()

    panel = BrowserPanel(overview_provider=Preview)
    view = panel.view
    try:
        with patch("soundexplorer._view.time") as clock:
            clock.monotonic.return_value = 10.0
            assert panel.open(wav)
            view._refresh()
            first = view._picture
            assert first is not None

            clock.monotonic.return_value = 10.03
            view.scan.version = 2
            view._refresh()
            assert view._picture is first

            clock.monotonic.return_value = 10.16
            view.scan.version = 3
            view._refresh()
            assert view._shown_version == 3 and view._picture is not first

            view.scan.version = 4
            view._refresh()
            assert view._shown_version == 4 and not view._poll.isActive()

            view.set_view(12000, 48000)
            view._refresh()
            assert view._shown_version == 1
    finally:
        panel.release()


def test_progress_and_level_guides_exclude_provisional_pixels(app, wav):
    from soundexplorer._render import _NO_WINDOW, _PENDING
    from soundexplorer.overview import OverviewStatus

    class Preview(_ConstantOverview):
        phase = 0

        def run(self, stop):
            return True

        def status(self):
            return OverviewStatus(
                self.phase,
                self.phase > 0,
                self.phase == 2,
                self.phase / 2,
                sampled=self.request.start > 0,
                windows_per_column=32,
            )

        def result(self):
            if not self.phase:
                return None
            super().run(lambda: False)
            self.picture.count[1:3] = 0
            self.picture.visited[1] = False
            return self.picture

    panel = BrowserPanel(overview_provider=Preview)
    view = panel.view
    try:
        assert panel.open(wav)
        panel.guides.setChecked(True)
        assert "Full scan · processing 0%" in view.describe()
        view.scan.phase = 1
        view._refresh()
        assert "Full scan · processing 50%" in panel.status.text()
        picture = view._picture
        assert np.all(picture.pixels[:, 1] == _PENDING)
        assert np.all(picture.pixels[:, 2] == _NO_WINDOW)
        assert not picture.gap.any()
        for column, reason in [(1, "not inspected"), (2, "no window")]:
            x = view._plot_rect().left() + column + 0.5
            assert view.level_at(view.frame_at(x), 3000, 0) is None
            move_pointer(view, x, view._y_of(3000))
            assert [g.text for g in view._guides()] == [f"3.00 kHz · {reason}"] * 2
        assert view.level_at(48000, 3000, 0) == pytest.approx(-20)
        view.set_view(24000, 72000)
        assert view.level_at(48000, 3000, 0) is None
        assert (
            "Sampled scan · up to 32 windows per pixel · processing 0%"
            in view.describe()
        )
        view.scan.phase = 2
        assert view.finish()
        assert "Sampled scan · up to 32 windows per pixel · finished" in view.describe()
    finally:
        panel.release()


def test_complete_overview_waveform_without_spectral_centre(app, wav):
    from soundexplorer.overview import complete_overview

    panel = BrowserPanel(overview_provider=complete_overview)
    try:
        assert panel.open(wav)
        view = panel.view
        view.set_view(0, 4800)
        assert view.finish()
        assert "Complete overview" in view.describe()
        picture = view._picture
        only_wave = picture.waveform_available & ~picture.available
        assert only_wave.any()
        assert picture.high[only_wave].max() == 16000 / 32768
        request = view.overview_request
        i = np.flatnonzero(only_wave)[0]
        frame = request.edges[i : i + 2].mean()
        assert view.scan.result().count[i] == 0
        assert view.level_at(frame, 3000, 0) == view.level_at(0, 3000, 0)
        assert view.level_at(frame, 3000, 0) is not None
    finally:
        panel.release()


def test_guides_follow_the_displayed_spectrum_across_half_hop_boundaries(window):
    panel, view = window.panel, window.panel.view
    panel.guides.setChecked(True)
    # One frame per pixel, with pixel midpoints at integer frames. The first
    # visible window is truncated at the file boundary. The second is full.
    view.set_view(0.5, 0.5 + view._columns())
    assert view.finish()
    assert view.scan.status().hop_frames == 120
    for channel, frequency in enumerate((3000, 12000)):
        before = view.level_at(120, frequency, channel)
        after = view.level_at(240, frequency, channel)
        assert before is not None and after is not None and before != after
        for frame, expected in ((179, before), (180, after), (181, after)):
            assert view.level_at(frame, frequency, channel) == expected
            move_pointer(view, view._x_of(frame), view._y_of(frequency))
            assert view._guides()[channel].text.endswith(f" · {expected:.1f} dB")

    # A close view between centres cannot borrow spectra from outside the view.
    view.set_view(150, 210)
    assert view.finish()
    assert view._level_readout(180, 3000, 0) == (None, "no window")


def test_overview_switch_and_restore(app, wav, tmp_path):

    store = QSettings(str(tmp_path / "overview.ini"), QSettings.Format.IniFormat)
    panel = BrowserPanel()
    try:
        panel.restore(store)
        assert panel.open(wav)
        view = panel.view
        assert view.finish()
        assert panel.overview.currentData() == "progressive"
        view.select(24000, 72000, 2000, 4000)
        selection = view.selection
        panel.overview.setCurrentText("Complete")
        assert view.finish()
        assert view.settings.overview == "complete"
        assert view.selection == selection
        assert view.scan.status().hop_frames == 120
        assert view.scan.result().count.sum() == 800
        job = view.scan
        panel.statistic.setCurrentText("Maximum")
        assert view.scan is job
        panel.window_duration.setCurrentIndex(panel.window_duration.findText("6"))
        assert view.finish()
        assert view.scan.status().hop_frames == 72
    finally:
        panel.release()

    restored = BrowserPanel()
    try:
        restored.restore(store)
        assert restored.overview.currentText() == "Complete"
        assert restored.open(wav)
        assert restored.view.finish()
        assert restored.view.scan.status().hop_frames == 72
        previous = restored.view.scan
        restored.overview.setCurrentText("Progressive")
        assert restored.view.finish()
        assert restored.view.scan is not previous
        assert restored.view.scan.status().hop_frames == 72
        assert store.value("overview") == "progressive"
    finally:
        restored.release()


def test_host_overview_preserves_standalone_preference(app, wav, tmp_path):
    store = QSettings(str(tmp_path / "overview.ini"), QSettings.Format.IniFormat)
    store.setValue("overview", "complete")
    host = BrowserPanel(overview_provider=_ConstantOverview)
    try:
        host.restore(store)
        assert host.overview.isHidden()
        assert host.open(wav) and host.view.finish()
        assert isinstance(host.view.scan, _ConstantOverview)
        host.db_range.setValue(45)
        assert store.value("overview") == "complete"
    finally:
        host.release()


def test_complete_draws_cells_only_within_the_same_extent(app, make_wav):
    from sound import AudioFile, SegmentedSound

    a = AudioFile(make_wav("a.wav", np.full(64, 8000)))
    b = AudioFile(make_wav("b.wav", np.zeros(4000)))
    with SegmentedSound([a, b], [0, 80]) as src:
        panel = BrowserPanel()
        try:
            # At a 240-frame hop the nearest centre to 100 is across the gap.
            panel.set_window_ms(20)
            panel.overview.setCurrentText("Complete")
            panel.show_sound(src)
            view = panel.view
            assert view.finish()
            pic = view._picture
            edges = view.overview_request.edges
            mid = (edges[1:] + edges[:-1]) / 2
            i = np.argmin(abs(mid - 40))
            assert pic.spectrum_source[i] == 0
            assert not pic.available[i]
            np.testing.assert_array_equal(pic.pixels[:, i], pic.pixels[:, 0])
            assert view.level_at(mid[i], 0, 0) == view.level_at(0, 0, 0)
            assert view.level_at(0, 0, 0) is not None
            assert view._level_readout(70, 0, 0)[1] == "gap"
            j = np.argmin(abs(mid - 100))
            assert pic.spectrum_source[j] == j
            assert view._level_readout(100, 0, 0)[1] == "no window"
        finally:
            panel.release()


def test_sample_zoom_limit_and_transition(window):
    view = window.panel.view
    x = view._plot_rect().left() + view._columns() / 4
    anchor = view.frame_at(x)
    for _ in range(3):
        view.zoom(1e-8, at=view.frame_at(x))
        assert view.frame_at(x) == pytest.approx(anchor, abs=1e-8)
        assert view.stop - view.start == pytest.approx(view._columns() / 20)
    assert view.finish()
    assert view._picture.samples is not None
    view.set_view(0, 2 * view._columns())
    assert view.finish() and len(view._picture.samples) == 2 * view._columns()
    view.set_view(0, 2 * view._columns() + 1)
    assert view.finish() and view._picture.samples is None


@pytest.mark.parametrize("mode", ["Progressive", "Complete"])
def test_sample_pointer_and_signed_calibration(app, make_wav, mode):
    from sound import Channel, write_sidecar

    data = np.zeros((4096, 2))
    data[48] = [8192, -16384]
    data[49] = [-1, 0]
    wav = make_wav("detail.wav", data)
    sidecar = write_sidecar(wav, channels=[Channel("mic", -2.0, "Pa"), "other"])
    panel = BrowserPanel()
    try:
        panel.overview.setCurrentText(mode)
        assert panel.open(sidecar)
        panel.show_channels([0, 1])
        view = panel.view
        view.set_view(10.25, 100.25)
        assert view.finish()
        for channel in (0, 1):
            pic = view._pictures[channel]
            np.testing.assert_array_equal(pic.samples, data[11:101, channel] / 32768)
            assert pic.amplitude == (0.25, 0.5)[channel]
        if mode == "Complete":
            assert not view._picture.available.any()
        move_pointer(view, view._x_of(48.4), view._wave_rect(0).center().y())
        assert (
            view.pointer
            == "Sample: 0.001000 s · Frame: 48 · Amplitude: 0.25 FS · -0.5 Pa"
        )
        move_pointer(view, view._x_of(48), view._wave_rect(1).center().y())
        assert view.pointer == "Sample: 0.001000 s · Frame: 48 · Amplitude: -0.5 FS"
        move_pointer(view, view._x_of(48.6), view._wave_rect(0).center().y())
        assert "Sample: 0.001021 s · Frame: 49" in view.pointer
        view.pan(1)
        assert view.finish()
        assert "Frame: 139" in view.pointer
        assert not view.grab().isNull()
    finally:
        panel.release()


def test_detail_gap_and_markers(app, make_wav):
    from unittest.mock import Mock

    from sound import AudioFile, SegmentedSound

    a = AudioFile(make_wav("a.wav", np.ones(40)))
    b = AudioFile(make_wav("b.wav", -np.ones(40)))
    with SegmentedSound([a, b], [0, 60], fill=0) as src:
        panel = BrowserPanel()
        try:
            view = panel.view
            view.resize(700, 400)
            panel.show_sound(src)
            assert view.finish()
            pic = view._picture
            assert np.isnan(pic.samples[40:60]).all()
            wave = view._wave_rect()
            painter = Mock()
            view._paint_samples(painter, wave, pic)
            assert painter.drawEllipse.call_count == 80
            left, right = painter.drawPolyline.call_args_list
            assert left.args[0].last().x() == view._x_of(39)
            assert right.args[0].first().x() == view._x_of(60)
            move_pointer(view, view._x_of(39.8), wave.center().y())
            assert "Frame: 39" in view.pointer
            move_pointer(view, view._x_of(59.9), wave.center().y())
            assert view.pointer.endswith(" · gap")
            assert view._sample_at(view._x_of(59.9), wave.center().y(), 0) == "gap"
            view.resize(300, 400)
            painter.reset_mock()
            view._paint_samples(painter, wave, pic)
            assert painter.drawPolyline.call_count == 2
            painter.drawEllipse.assert_not_called()
        finally:
            panel.release()


@pytest.mark.parametrize("bits", [8, 24])
def test_detail_native_codes(app, make_wav, bits):
    from sound import AudioFile

    scale = 2 ** (bits - 1)
    data = np.array([-scale, -1, 0, scale - 1])
    path = make_wav("native.wav", data + (128 if bits == 8 else 0), bits=bits)
    with AudioFile(path, dtype="native") as src:
        panel = BrowserPanel()
        try:
            panel.show_sound(src)
            assert panel.view.finish()
            np.testing.assert_array_equal(panel.view._picture.samples, data / scale)
        finally:
            panel.release()


def test_progressive_status_tracks_sampling_as_view_changes(app):

    from sound import Sound

    class Missing(Sound):
        def _read(self, start, stop, channels):
            pytest.fail("read inside gap")

    with Missing(
        samplerate=48000, nframes=48000000, nchannels=1, dtype="float32", coverage=[]
    ) as src:
        panel = BrowserPanel()
        try:
            panel.show_sound(src)
            view = panel.view
            assert view.finish()
            assert (
                "Sampled scan · up to 32 windows per pixel · grid hop 120 frames"
                in view.describe()
            )
            assert "Complete overview" not in view.describe()
            view.set_view(0, 48000)
            assert view.finish()
            assert "Complete overview · hop 120 frames" in view.describe()
            assert panel.overview.currentText() == "Progressive"
        finally:
            panel.release()


@pytest.mark.parametrize("sampled", [False, True])
def test_cached_overview_reports_source_and_independent_availability(app, wav, sampled):
    class Cached(_ConstantOverview):
        def status(self):
            return dataclasses.replace(
                super().status(), sampled=sampled, cached=True, hop_frames=256
            )

        def _make_picture(self):
            picture = super()._make_picture()
            spectrum = picture.visited.copy()
            waveform = spectrum.copy()
            spectrum[1] = False
            waveform[2] = False
            return dataclasses.replace(picture, count=spectrum, sample_count=waveform)

    panel = BrowserPanel(overview_provider=Cached)
    try:
        assert panel.open(wav) and panel.view.finish()
        expected = "Cached sampled scan" if sampled else "Cached overview"
        assert expected in panel.view.describe()
        assert "Complete overview" not in panel.view.describe()
        picture = panel.view._picture
        assert picture.available[:3].tolist() == [True, False, True]
        assert picture.waveform_available[:3].tolist() == [True, True, False]
    finally:
        panel.release()


def test_reference_controls_and_full_export(app, tmp_path, monkeypatch, wav):
    window = BrowserWindow()
    window.show()
    panel = window.panel
    try:
        assert not window.markers.isVisible()
        window.open_reference_action.trigger()
        app.processEvents()
        assert panel.view.finish()
        assert window.properties.isVisible()
        assert "1050" in window.properties.widget().toPlainText()
        assert not window.markers.isChecked()
        before = panel.view.grab().toImage()
        job = panel.view.scan
        window.markers.trigger()
        assert panel.view.grab().toImage() != before
        assert panel.view.scan is job
        assert panel.save_reference_action.isEnabled()
        panel.view.select(48000, 96000)
        selection = panel.view.selection
        target = tmp_path / "reference.wav"
        monkeypatch.setattr(
            QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "")
        )
        panel.save_reference_action.trigger()
        assert panel.finish_saving()
        assert panel.view.selection == selection
        with open_sound(target) as copy:
            assert copy.samplerate == 48000
            np.testing.assert_array_equal(copy.read_frames(), panel.sound.read_frames())
        assert panel.open(wav)
        assert not window.properties.isVisible()
        assert not window.markers.isVisible() and not window.markers.isChecked()
        assert not panel.save_reference_action.isVisible()
    finally:
        window.close()


def test_explorer_opens_reference_in_own_browser(app):
    from soundexplorer.browser import _open_windows

    explorer = ExplorerWindow()
    existing = _open_windows.copy()
    try:
        explorer.open_reference_action.trigger()
        [window] = _open_windows - existing
        assert window.panel.sound.nframes == 480000
        assert explorer.browser.sound is None
    finally:
        for window in _open_windows - existing:
            window.close()
        explorer.close()


@pytest.mark.parametrize(
    "rate,length,padding,bin_index",
    [
        (48000, 480, 1, 10),
        (48000, 480, 1, 60),
        (48000, 480, 1, 180),
        (44100, 441, 1, 180),
        (44100, 441, 2, 360),
    ],
)
def test_rendered_tone_centres(app, rate, length, padding, bin_index):
    # Inspect the final Qt image, including the zoom transform.
    # Inspecting only the array of bins would miss a half-pixel translation.
    hz = bin_index * rate / (length * padding)
    samples = np.cos(2 * np.pi * hz * np.arange(rate) / rate)
    window = BrowserWindow(ArraySound(samples, samplerate=rate))
    try:
        window.show()
        app.processEvents()
        panel, view = window.panel, window.panel.view
        panel.colormap.setCurrentIndex(panel.colormap.findData("grey"))
        panel.padding.setCurrentIndex(panel.padding.findData(padding))
        view.set_band(hz - 400, hz + 400)
        assert view.finish()
        assert view.overview_request.nfft == length
        image = view.grab().toImage()
        plot = view._plot_rect()
        scale = image.devicePixelRatio()
        ys = np.arange(
            int((plot.top() + 10) * scale), int((plot.bottom() - 10) * scale)
        )
        intensity = np.array(
            [image.pixelColor(int(plot.center().x() * scale), int(y)).red() for y in ys]
        )
        assert np.ptp(intensity) > 100
        peak = (ys[intensity == intensity.min()].mean() + 0.5) / scale
        assert abs(peak - plot.center().y()) <= 2
        # The whole peak bin has one colour, right up to its half-bin edges.
        bin_height = plot.height() * scale * rate / (length * padding) / 800
        distance = abs(ys + 0.5 - plot.center().y() * scale)
        assert np.all(intensity[distance < bin_height / 2 - 1] == intensity.min())
        assert np.all(intensity[distance > bin_height / 2 + 1] > intensity.min())
        # Probe both sides of the peak bin, including odd FFTs.
        frame = view.scan.status().hop_frames * 10 + length % 2 / 2
        for offset in (-0.35, 0.35):
            probe = hz + offset * rate / (length * padding)
            assert view.level_at(frame, probe, 0) == pytest.approx(0, abs=1e-4)
        assert view.level_at(frame, rate / 2, 0) is not None
    finally:
        window.close()


def test_smoothing_only_when_frequency_bins_share_a_device_pixel(app):
    from soundexplorer._view import SpectrogramView

    view = SpectrogramView()
    try:
        view.resize(320, 240)
        view.apply(ViewSettings(nfft=2048))
        view.set_sound(ArraySound(np.zeros(4800), samplerate=48000))
        view.show()
        app.processEvents()
        assert view.finish()
        plot = view._plot_rect()
        scale = view.devicePixelRatioF()
        for bins_per_pixel in (1.0, 1.5):
            span = plot.height() * scale * bins_per_pixel * view._picture.bin_hz
            view.set_band(0, span)
            # Alternating black and white rows make any blending visible.
            view._picture.pixels[::2] = 0xFF000000
            view._picture.pixels[1::2] = 0xFFFFFFFF
            image = view.grab().toImage()
            x = int(plot.center().x() * scale)
            colours = {
                image.pixelColor(x, y).red()
                for y in range(
                    int(plot.top() * scale) + 10, int(plot.bottom() * scale) - 10
                )
            }
            if bins_per_pixel == 1:
                assert colours == {0, 255}
            else:
                assert any(0 < value < 255 for value in colours)
    finally:
        view.set_sound(None)
        view.close()


def test_first_sample_and_view_duration(app):
    panel = BrowserPanel()
    try:
        # 840 columns at maximum zoom show 42 frames (0.875 ms at 48 kHz).
        view = panel.view
        panel.resize(914, 520)
        panel.show_sound(ArraySound(np.zeros(48000), samplerate=48000))
        panel.show()
        app.processEvents()
        view.set_view(0, 1)
        assert view.finish()
        wave = view._wave_rect()
        x, y = wave.left(), wave.center().y()
        assert view._x_of(0) == x
        before = view.grab().toImage()
        scale = before.devicePixelRatio()
        # The unhighlighted first dot extends into the left margin.
        assert before.pixelColor(
            round(x * scale) - 1, round(y * scale)
        ) != before.pixelColor(round(x * scale) - 1, round((y + 8) * scale))
        move_pointer(view, x + 7, y)
        assert panel.status.text().startswith(
            "Sample: 0.000000 s · Frame: 0 · Amplitude: 0 FS\n"
            "View duration: 0.875 ms · 20 pixels/frame"
        )
        after = view.grab().toImage()
        for dx in (-2, 2):
            assert before.pixelColor(
                round((x + dx) * scale), round(y * scale)
            ) != after.pixelColor(round((x + dx) * scale), round(y * scale))
        move_pointer(view, x + 11, y)
        assert view.pointer.startswith("Sample: 0.000021 s · Frame: 1")
        view.leaveEvent(None)
        assert view.grab().toImage() == before
    finally:
        panel.release()


def test_time_guide_tracks_both_channels_and_snaps_only_over_wave(app):
    from soundexplorer._reference import ReferenceSound

    panel = BrowserPanel()
    try:
        view = panel.view
        panel.resize(1074, 600)
        panel.show_sound(ReferenceSound())
        panel.show_channels([0, 1])
        panel.guides.setChecked(True)
        panel.show()
        app.processEvents()
        view.set_view(467980, 468080)
        assert view.finish()
        original = view.grab().toImage()
        scale = original.devicePixelRatio()

        def changed(x, y):
            point = QPoint(round(x * scale), round(y * scale))
            return view.grab().toImage().pixelColor(point) != original.pixelColor(point)

        for lane, frame in enumerate((468000, 468048)):
            x = view._x_of(frame)
            move_pointer(view, x + 3, view._wave_rect(lane).center().y())
            assert (
                view.pointer
                == f"Sample: {frame / 48000:.6f} s · Frame: {frame} · Amplitude: 0.5 FS"
            )
            for wave, plot in view._lanes():
                for y in (wave.top() + 8, plot.bottom() - 12):
                    assert changed(round(x), y)
                    assert not changed(round(x) + 3, y)
            move_pointer(view, x + 3, view._plot_rect(lane).center().y())
            for wave, plot in view._lanes():
                assert changed(round(x + 3), wave.top() + 8)
                assert not changed(round(x), wave.top() + 8)
                assert changed(plot.left() + 12, round(plot.center().y()))
    finally:
        panel.release()
