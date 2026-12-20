"""Waveform conventions, lazy reads and analysis lifetime."""

from dataclasses import FrozenInstanceError

import numpy as np
import pytest

import sound
from soundlab import Analysis, AnalysisSettings, Episode

pytestmark = pytest.mark.skipif(
    not hasattr(sound, "SoundSlice"), reason="requires sound with frame slicing"
)


def test_lazy_target_and_independent_caches(monkeypatch):
    data = np.arange(60, dtype=np.float32).reshape(30, 2)
    recording = sound.ArraySound(data, samplerate=8000)
    reads = []
    read = recording._read

    def track(start, stop, channels):
        reads.append((start, stop))
        return read(start, stop, channels)

    monkeypatch.setattr(recording, "_read", track)
    episode = Episode.from_recording(recording, 5, 15, margin=(7, 3))
    analysis = Analysis(episode)
    settings = AnalysisSettings()
    other = analysis.with_settings(settings)
    assert other.settings is settings
    assert other.episode is analysis.episode is episode
    assert reads == []
    target = analysis.waveform
    np.testing.assert_array_equal(target, data[5:15])
    assert target is analysis.waveform
    assert reads == [(5, 15)]
    context = analysis.waveform_with_margins
    assert context is analysis.waveform_with_margins
    np.testing.assert_array_equal(context, data[:18])
    assert analysis.waveform is target
    assert other.waveform is not target
    assert reads == [(5, 15), (0, 18), (5, 15)]
    other_target = other.waveform
    analysis.clear_cache()
    assert other.waveform is other_target
    assert analysis.waveform_with_margins is not context
    assert np.shares_memory(analysis.waveform, analysis.waveform_with_margins)
    np.testing.assert_array_equal(analysis.waveform, target)
    assert reads[-1] == (0, 18)
    assert len(reads) == 4


def test_frozen_configuration_and_read_only_arrays():
    recording = sound.ArraySound(np.arange(6.0), samplerate=1)
    analysis = Analysis(recording)
    assert analysis.episode.sound is recording
    assert analysis.settings == AnalysisSettings()
    with pytest.raises(FrozenInstanceError):
        analysis.settings = AnalysisSettings()
    with pytest.raises(FrozenInstanceError):
        analysis.episode = Episode(recording)
    with pytest.raises(FrozenInstanceError):
        analysis.settings.extra = True
    with pytest.raises(TypeError, match="AnalysisSettings"):
        Analysis(recording, settings={})
    with pytest.raises(TypeError, match="Episode or Sound"):
        Analysis(np.arange(6))
    assert analysis.waveform_with_margins is analysis.waveform
    part = Analysis(Episode(recording, 2, 5))
    for values in (analysis.waveform, part.waveform_with_margins, part.waveform):
        assert values.shape[1] == 1
        assert values.dtype == np.float64
        with pytest.raises(ValueError):
            values[0, 0] = 123
        with pytest.raises(ValueError):
            values.setflags(write=True)


def test_failure_retries_without_losing_target(monkeypatch):
    recording = sound.ArraySound(np.arange(8.0), samplerate=1)
    analysis = Analysis(Episode(recording, 1, 7))
    target = analysis.waveform
    read = recording._read

    def fail_once(start, stop, channels):
        monkeypatch.setattr(recording, "_read", read)
        raise OSError("read failed")

    monkeypatch.setattr(recording, "_read", fail_once)
    with pytest.raises(OSError, match="read failed"):
        _ = analysis.waveform_with_margins
    np.testing.assert_array_equal(analysis.waveform_with_margins[:, 0], np.arange(8))
    assert analysis.waveform is target


@pytest.mark.parametrize("bits", [8, 16, 24, 32])
def test_native_wave_matches_float64_reader(make_wav, bits):
    scale = 1 << (bits - 1)
    codes = np.array([-scale, -1, 0, 1, scale - 1], dtype=np.int64)
    path = make_wav("native.wav", codes + (128 if bits == 8 else 0), bits=bits)
    with sound.AudioFile(path, dtype="native") as native:
        samples = Analysis(native).waveform
    assert samples.dtype == np.float64
    np.testing.assert_array_equal(samples[:, 0], codes / scale)
    with sound.AudioFile(path, dtype="float64") as floating:
        np.testing.assert_array_equal(samples, floating.read_frames())


def test_signed_pcm8():
    data = np.array([-128, 0, 127], dtype=np.int8)
    analysis = Analysis(sound.ArraySound(data, samplerate=1))
    np.testing.assert_array_equal(analysis.waveform[:, 0], [-1, 0, 127 / 128])


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_float_samples_preserve_levels_and_nonfinite_values(dtype):
    data = np.array(
        [[2.25, -3.2], [np.nan, np.inf], [1 + 2**-40, -np.inf]], dtype=dtype
    )
    recording = sound.ArraySound(
        data,
        samplerate=8000,
        channels=[sound.Channel("a", 2, "Pa"), sound.Channel("b", -1, "Pa")],
    )
    waveform = Analysis(recording).waveform
    assert waveform.dtype == np.float64
    np.testing.assert_array_equal(waveform, data)


@pytest.mark.parametrize("fill", [None, 0])
@pytest.mark.parametrize("gap", [1, 4, 7])
def test_gaps_rejected_before_read(monkeypatch, fill, gap):
    recording = sound.ArraySound(
        np.ones(10),
        samplerate=1,
        fill=fill,
        coverage=[sound.Extent(0, gap), sound.Extent(gap + 1, 10)],
    )
    analysis = Analysis(Episode.from_recording(recording, 3, 7, margin=2))
    with monkeypatch.context() as patch:
        patch.setattr(recording, "_read", lambda *args: pytest.fail("unexpected read"))
        with pytest.raises(ValueError, match="missing audio"):
            _ = analysis.waveform_with_margins
        if gap == 4:
            with pytest.raises(ValueError, match="target"):
                _ = analysis.waveform
            return
    np.testing.assert_array_equal(analysis.waveform, np.ones((4, 1)))


def test_scheduled_silence():
    call = sound.ArraySound(np.ones(2), samplerate=1)
    sequence = sound.SegmentedSound([call, call], [0, 4], kind="sequence")
    np.testing.assert_array_equal(Analysis(sequence).waveform[:, 0], [1, 1, 0, 0, 1, 1])
