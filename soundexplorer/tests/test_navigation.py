"""Browser coordinates and playback following without a Qt application."""

from soundexplorer._navigation import (
    Selection,
    clipped_selection,
    frame_range,
    frequency_band,
    playback_page,
)


def test_zoom_preserves_span_at_edges_and_respects_short_recordings():
    assert frame_range(-50, 450, 1000, 100) == (0, 500)
    assert frame_range(950, 951, 1000, 100) == (950, 955)
    assert frame_range(0, 1, 60, 100) == (0, 5)
    assert frame_range(0, 1, 3, 100) == (0, 3)
    assert frame_range(0, 1, 0, 100) == (0, 0)


def test_band_zoom_respects_nyquist_and_minimum_width():
    assert frequency_band(23999, 24000, 24000) == (23880, 24000)
    assert frequency_band(-100, 400, 24000) == (0, 500)
    assert frequency_band(0, float("inf"), 24000) is None


def test_selection_clips_instead_of_moving_and_keeps_fractional_frames():
    assert clipped_selection(120, 10.25, 3000, -100, 100, 2000) == Selection(
        10.25, 100, 0, 2000
    )
    assert clipped_selection(-100, 0, 0, 2000, 100, 2000) is None
    assert clipped_selection(0, 100, 2500, 2000, 100, 2000) is None


def test_follow_playback_only_when_crossing_the_visible_right_edge():
    assert playback_page(100, 200, 190, 200, 600) == (200, 300)
    assert playback_page(100, 200, 190, 450, 600) == (450, 550)
    assert playback_page(100, 200, 190, 600, 600) is None
    assert playback_page(100, 200, 90, 210, 600) is None
    assert playback_page(100, 200, None, 210, 600) is None
