"""Analytical checks of target spectra, window alignment and contour selection."""

from dataclasses import FrozenInstanceError, replace
from importlib import import_module

import numpy as np
import pytest

import sound
import soundlab as sl
from soundlab.representations import peak_frequency, spectrogram

BOX = sl.SpectrogramSettings(
    window_ms=8, hop_fraction=0.5, window="boxcar", max_bin_spacing=None
)
needs_episode = pytest.mark.skipif(
    not hasattr(sound, "SoundSlice"), reason="requires sound with frame slicing"
)


@pytest.mark.parametrize(
    "rate,width,step,fft",
    [
        (16000, 160, 40, 512),
        (44100, 441, 110, 1024),
        (48000, 480, 120, 1024),
        (96000, 960, 240, 2048),
    ],
)
def test_resolve(rate, width, step, fft):
    settings = sl.SpectrogramSettings()
    assert settings.resolve(rate) == sl.SpectrogramGrid(rate, "hann", width, step, fft)
    assert replace(settings, max_bin_spacing=None).resolve(rate).fft_frames == width
    with pytest.raises(FrozenInstanceError):
        settings.window_ms = 20


def test_rounding_and_minimum_fft():
    settings = sl.SpectrogramSettings(window_ms=10.5, max_bin_spacing=1000)
    assert settings.resolve(1000) == sl.SpectrogramGrid(1000, "hann", 10, 2, 16)
    assert replace(settings, window_ms=11.5).resolve(1000).window_frames == 12
    assert replace(BOX, max_bin_spacing=125).resolve(1000).fft_frames == 8
    assert replace(BOX, max_bin_spacing=124.99).resolve(1000).fft_frames == 16


@pytest.mark.parametrize(
    "changes",
    [
        dict(window_ms=True),
        dict(window_ms=0),
        dict(window_ms=3),
        dict(hop_fraction=0.001),
        dict(hop_fraction=1.1),
        dict(window="unknown"),
        dict(max_bin_spacing=np.inf),
        dict(max_bin_spacing=-1),
    ],
)
def test_invalid_settings(changes):
    with pytest.raises(ValueError):
        sl.SpectrogramSettings(**changes).resolve(1000)


@pytest.mark.parametrize(
    "samples",
    [
        np.zeros(7),
        np.ones((8, 0)),
        np.ones((8, 2, 2)),
        np.ones(8, dtype=complex),
        [np.nan] * 8,
        [np.inf] * 8,
    ],
)
def test_bad_target(samples):
    with pytest.raises(ValueError):
        spectrogram(samples, 1000, BOX)


def test_centred_complete_windows_and_mean():
    x = np.arange(23, dtype=float)
    spg = spectrogram(x, 1000, BOX)
    assert spg.psd.shape == (4, 5, 1)
    assert spg.samplerate == 1000
    np.testing.assert_allclose(spg.times, [0.0045, 0.0085, 0.0125, 0.0165])
    np.testing.assert_array_equal(spg.frequencies, [0, 125, 250, 375, 500])
    np.testing.assert_allclose(
        spg.psd[:, 0, 0], np.array([4.5, 8.5, 12.5, 16.5]) ** 2 * 8 / 1000
    )
    x[[0, 21, 22]] = 1e6
    np.testing.assert_array_equal(spg.psd, spectrogram(x, 1000, BOX).psd)
    spectrum = spg.mean_spectrum()
    np.testing.assert_array_equal(spectrum.frequencies, spg.frequencies)
    np.testing.assert_allclose(spectrum.psd, spg.psd.sum(axis=0) / 4)
    for arr in (
        spg.times,
        spg.psd,
        spg.frequencies,
        spectrum.psd,
        spectrum.frequencies,
    ):
        with pytest.raises(ValueError):
            arr.setflags(write=True)


@pytest.mark.parametrize(
    "window", ["hann", "hamming", "blackman", "boxcar", "gaussian_praat"]
)
@pytest.mark.parametrize("width,spacing", [(9, None), (10, None), (9, 50)])
def test_direct_dft_and_integrated_power(window, width, spacing):
    settings = sl.SpectrogramSettings(
        window_ms=width, window=window, max_bin_spacing=spacing
    )
    data = np.random.default_rng(42).normal(size=(width, 2))
    spg = spectrogram(data, 1000, settings)
    n = np.arange(width)
    theta = 2 * np.pi * n / width
    w = {
        "boxcar": np.ones(width),
        "hann": (1 - np.cos(theta)) / 2,
        "hamming": 0.54 - 0.46 * np.cos(theta),
        "blackman": 0.42 - 0.5 * np.cos(theta) + 0.08 * np.cos(2 * theta),
        "gaussian_praat": (
            np.exp(-48 * ((n - (width - 1) / 2) / width) ** 2) - np.exp(-12)
        )
        / (1 - np.exp(-12)),
    }[window]
    np.testing.assert_allclose(spg.grid.coefficients(), w, atol=1e-15)
    assert spg.times[0] == pytest.approx((n @ w**2) / sum(w**2) / 1000)
    size = width if spacing is None else 32
    # Fold the negative half of a full DFT into the positive frequencies.
    matrix = np.exp((-2j * np.pi / size) * np.outer(np.arange(size), n))
    raw = abs(matrix @ (w[:, None] * data)) ** 2 / (1000 * sum(w**2))
    expected = np.zeros((size // 2 + 1, 2))
    for k, row in enumerate(raw):
        expected[min(k, size - k)] += row
    np.testing.assert_allclose(spg.psd[0], expected, atol=1e-16)
    np.testing.assert_allclose(
        spg.psd.sum(axis=1)[0] * 1000 / size, (w**2 @ data**2) / sum(w**2)
    )


def test_tones_dc_and_silence():
    n = np.arange(8)
    x = np.column_stack([np.ones(8), np.cos(n * np.pi / 2), (-1.0) ** n, np.zeros(8)])
    spg = spectrogram(x, 1000, BOX)
    np.testing.assert_allclose(spg.psd.sum(axis=1) * 125, [[1, 0.5, 1, 0]])
    contour = peak_frequency(spg)
    np.testing.assert_array_equal(contour.values, [[0, 250, 500, np.nan]])
    np.testing.assert_array_equal(contour.times, spg.times)
    assert contour.unit == "Hz"
    assert not contour.values.flags.writeable
    np.testing.assert_array_equal(
        peak_frequency(spg, low=250, high=250).values, [[np.nan, 250, np.nan, np.nan]]
    )


def test_ties_and_band():
    spg = spectrogram([1, 0, 0, 0, 0, 0, 0, 0], 1000, BOX)
    assert peak_frequency(spg).values.item() == 125
    assert peak_frequency(spg, low=126, high=250).values.item() == 250
    for bounds in [(1, 124), (300, 250), (np.nan, 500), (0, np.inf)]:
        with pytest.raises(ValueError):
            peak_frequency(spg, low=bounds[0], high=bounds[1])


def test_block_size_is_numerically_irrelevant(monkeypatch):
    x = np.random.default_rng(12).normal(size=(2200, 3))
    expected = spectrogram(x, 44100)
    module = import_module("soundlab.representations.spectrogram")
    monkeypatch.setattr(module, "_BLOCK_BYTES", 1)
    np.testing.assert_allclose(
        spectrogram(x, 44100).psd, expected.psd, rtol=1e-13, atol=1e-18
    )


@needs_episode
def test_cache_effective_settings_and_target_only(monkeypatch):
    data = np.arange(50, dtype=float)
    recording = sound.ArraySound(data, samplerate=1000, coverage=[sound.Extent(5, 45)])
    episode = sl.Episode(recording, 5, 45)
    analysis = sl.Analysis(episode, settings=sl.AnalysisSettings(BOX))
    calls = []
    read = recording._read

    def track(start, stop, channels):
        calls.append((start, stop))
        return read(start, stop, channels)

    monkeypatch.setattr(recording, "_read", track)
    peaks = analysis.peak_frequency
    assert peaks is analysis.get_peak_frequency(low=0, high=500)
    assert peaks is not analysis.get_peak_frequency(low=100)
    assert analysis.get_peak_frequency(low=100) is analysis.get_peak_frequency(low=125)
    assert analysis.spectrogram is analysis.spectrogram_unpadded
    assert analysis.spectrogram is analysis.get_spectrogram(
        replace(BOX, window_ms=8.1, max_bin_spacing=125)
    )
    assert analysis.spectrum is analysis.spectrum
    np.testing.assert_array_equal(
        analysis.spectrogram.psd, spectrogram(data[5:45], 1000, BOX).psd
    )
    padded = analysis.get_spectrogram(replace(BOX, max_bin_spacing=50))
    assert padded.fft_frames == 32
    assert padded is not analysis.spectrogram
    assert (
        analysis.get_spectrogram(replace(BOX, window="hann"))
        is not analysis.spectrogram
    )
    assert calls == [(5, 45)]
    analysis.clear_cache()
    assert analysis.peak_frequency is not peaks
    assert calls == [(5, 45)] * 2


@needs_episode
def test_annotation_does_not_limit_search_or_channels():
    rec = sound.ArraySound(np.ones((100, 2)), samplerate=1000)
    ann = sound.Annotation.of(rec, 5, 90, low=150, high=400, channel=1)
    a = sl.Analysis(sl.Episode.from_annotation(rec, ann))
    assert a.spectrogram is not a.spectrogram_unpadded
    assert a.peak_frequency.values.shape[1] == 2
    np.testing.assert_array_equal(
        a.peak_frequency.values, peak_frequency(a.spectrogram).values
    )
    assert np.all(a.peak_frequency.values < 150)
