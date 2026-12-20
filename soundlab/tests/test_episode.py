"""Coordinates, context and lifetime of analysis episodes."""

import gc
import weakref
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from conftest import ramp

import sound
from soundlab import Episode, EpisodeOrigin

pytestmark = pytest.mark.skipif(
    not hasattr(sound, "SoundSlice"), reason="requires sound with frame slicing"
)


def test_whole_and_direct_target():
    samples = ramp(10, 2)
    recording = sound.ArraySound(samples, samplerate=1000)
    whole = Episode(recording)
    assert whole.sound is recording
    assert (whole.start, whole.stop, whole.nframes) == (0, 10, 10)
    assert whole.left_margin == whole.right_margin == 0
    assert whole.origin == EpisodeOrigin(None, 0, 1000)
    part = Episode(recording, 1, 8)
    assert (part.left_margin, part.right_margin) == (1, 2)
    assert (part.nframes, part.nchannels, part.duration) == (7, 2, 0.007)
    assert isinstance(part.target, sound.SoundSlice)
    np.testing.assert_array_equal(part.target.read_frames(), samples[1:8])
    with pytest.raises(FrozenInstanceError):
        part.stop = 7
    with pytest.raises(FrozenInstanceError):
        part.origin.start_frame = 3


def test_nested_slice_clips_to_input_and_defers_reads(monkeypatch):
    recording = sound.ArraySound(ramp(100), samplerate=8000)
    reads = []
    read = recording._read

    def track(start, stop, channels):
        reads.append((start, stop))
        return read(start, stop, channels)

    monkeypatch.setattr(recording, "_read", track)
    excerpt = recording.slice_frames(20, 90).slice_frames(10, 60)
    part = Episode.from_recording(excerpt, np.int64(2), 47, margin=(5, np.int32(1)))
    assert part.origin.start_frame == 30
    assert (part.source_start, part.source_stop) == (32, 77)
    assert (part.left_margin, part.right_margin) == (2, 1)
    assert part.sound.nframes == 48
    assert part.complete and part.target_complete
    assert reads == []
    np.testing.assert_array_equal(part.target.read_frames(), ramp(45, first=32))
    assert reads == [(32, 77)]
    assert Episode(excerpt, 2, 47).origin == part.origin
    assert Episode.from_recording(excerpt, 42, 49, margin=4).right_margin == 1


def test_annotation_is_time_only():
    samples = ramp(12, 2)
    recording = sound.ArraySound(samples, samplerate=8000)
    annotation = sound.Annotation.of(recording, 3, 7, low=300, high=1300, channel=1)
    episode = Episode.from_annotation(recording, annotation, margin=2)
    assert (episode.start, episode.stop) == (2, 6)
    assert (episode.source_start, episode.source_stop) == (3, 7)
    np.testing.assert_array_equal(episode.sound.read_frames(), samples[1:9])
    np.testing.assert_array_equal(episode.target.read_frames(), samples[3:7])
    with pytest.raises(ValueError, match="point"):
        Episode.from_annotation(recording, sound.Annotation.of(recording, 3))


def test_file_clock_and_origin_survive_materialization(make_wav):
    data = ramp(100, 2)
    path = make_wav("episode.wav", data, samplerate=48000)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    rate = 47998.7
    channels = [sound.Channel("a", 2, "Pa"), sound.Channel("b", -1, "Pa")]
    description = sound.write_sidecar(
        path, samplerate=rate, start=start, channels=channels
    )
    with sound.open_sound(description) as recording:
        ref = weakref.ref(recording)
        episode = Episode.from_recording(
            recording.slice_frames(10, 80), 12, 36, margin=(2, 6)
        )
        assert episode.target.start_datetime == recording.datetime_at(22)
        memory = episode.materialize()
        assert memory.origin == episode.origin
    del recording, episode
    gc.collect()
    assert ref() is None
    assert memory.origin == EpisodeOrigin(description, 20, 48000)
    assert memory.source_start == 22 and memory.source_stop == 46
    assert memory.samplerate == rate
    assert memory.duration == 24 / rate
    assert isinstance(memory.sound, sound.ArraySound)
    assert memory.sound.start_datetime == start + timedelta(seconds=20 / rate)
    assert memory.sound.source_path is None
    assert memory.materialize().origin == memory.origin
    np.testing.assert_array_equal(
        memory.target.read_frames(calibrated=True), data[22:46] / 32768 * [2, -1]
    )


@pytest.mark.parametrize("fill", [None, 0])
@pytest.mark.parametrize("gap,target_complete", [(1, True), (4, False), (7, True)])
def test_missing_frames_in_target_or_margins(fill, gap, target_complete):
    recording = sound.ArraySound(
        ramp(10),
        samplerate=1,
        fill=fill,
        coverage=[sound.Extent(0, gap), sound.Extent(gap + 1, 10)],
    )
    episode = Episode.from_recording(recording, 3, 7, margin=2)
    for part in (episode, episode.materialize()):
        assert part.target_complete is target_complete
        assert not part.complete
        assert part.sound.fill == fill
        if fill is None:
            with pytest.raises(ValueError, match="gap"):
                part.sound.read_frames()
        else:
            assert part.sound.read_frames(gap - 1, 1)[0, 0] == 0


def test_scheduled_silence_is_complete():
    call = sound.ArraySound(np.ones(2), samplerate=1)
    sequence = sound.SegmentedSound([call, call], [0, 6], kind="sequence")
    episode = Episode.from_recording(sequence, 2, 6, margin=1)
    assert episode.complete and episode.target_complete
    np.testing.assert_array_equal(episode.target.read_frames(), np.zeros((4, 1)))


@pytest.mark.parametrize("start,stop", [(-1, 2), (0, 11), (4, 4), (7, 6)])
def test_invalid_target(start, stop):
    recording = sound.Silence(nframes=10, samplerate=1)
    with pytest.raises(ValueError, match="target"):
        Episode(recording, start, stop)
    with pytest.raises(ValueError, match="target"):
        Episode.from_recording(recording, start, stop, margin=10)


@pytest.mark.parametrize("bad", [True, np.bool_(False), 1.0, "1"])
def test_indices(bad):
    recording = sound.Silence(nframes=10, samplerate=1)
    with pytest.raises(TypeError):
        Episode(recording, bad, 4)
    with pytest.raises(TypeError):
        Episode.from_recording(recording, 0, bad)
    with pytest.raises(TypeError):
        Episode.from_recording(recording, 0, 1, margin=(0, bad))


@pytest.mark.parametrize("bad", [-1, (-1, 0), (0, -1), (), (1,), (1, 2, 3)])
def test_invalid_margins(bad):
    with pytest.raises(ValueError, match="margin"):
        Episode.from_recording(
            sound.Silence(nframes=10, samplerate=1), 0, 1, margin=bad
        )
