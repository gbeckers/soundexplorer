"""Public display overviews, independent of Qt and the measurement path."""

import numpy as np
import pytest

import sound as sound_library
from sound import AudioFile, Extent, SegmentedSound
from soundexplorer._scan import Scan
from soundexplorer.overview import OverviewRequest, progressive_overview


@pytest.mark.parametrize("width", [8, 200])
def test_legacy_provider_preserves_scan_results_and_channel_order(
    make_wav, width, monkeypatch
):
    monkeypatch.delattr(sound_library, "Spectrogram", raising=False)
    rng = np.random.default_rng(42)
    samples = rng.integers(-30000, 30000, (48000, 2))
    with AudioFile(make_wav("both.wav", samples)) as sound:
        settings = dict(channels=(1, 0), nfft=64, padding=2)
        request = OverviewRequest(sound, 100.25, 47000.75, width, **settings)
        reference = Scan(sound, 100.25, 47000.75, width, **settings)
        job = progressive_overview(request)
        assert not job.status().done and job.status().progress == 0
        assert request.edges[[0, -1]].tolist() == [100.25, 47000.75]
        assert request.frequencies[[0, 1, -1]].tolist() == [0, 375, 24000]
        assert job.run(lambda: False) and reference.run()
        status = job.status()
        assert status.done and status.ready and status.progress == 1
        assert status.sampled == (width == 8)
        result = job.result()
        result.validate(request)
        for channel, original in zip(
            result.channels, reference.snapshots(), strict=True
        ):
            for name in ("mean", "peak", "low", "high"):
                np.testing.assert_array_equal(
                    getattr(channel, name), getattr(original, name)
                )
            np.testing.assert_array_equal(result.count, original.count)
            np.testing.assert_array_equal(result.visited, original.visited)


def test_progress_is_independent_of_sampling_and_coverage(make_wav):
    a = AudioFile(make_wav("a.wav", np.zeros(48000)))
    b = AudioFile(make_wav("b.wav", np.zeros(48000)))
    with SegmentedSound([a, b], [0, 96000]) as sound:
        request = OverviewRequest(sound, 0, 144000, 30, nfft=64)
        job = progressive_overview(request)
        assert request.coverage == (Extent(0, 48000), Extent(96000, 144000))
        assert not job.run(lambda: job.status().ready)
        status = job.status()
        assert status.sampled and not status.done
        assert status.progress == 1 / 32
        result = job.result()
        assert result.visited.all()
        assert np.all(result.count[10:20] == 0)
        assert np.all(result.count[:10] == 1)
        assert np.all(result.channels[0].mean == 0)


def test_recorded_audio_can_be_missed_even_when_sampling_finishes(make_wav):
    a = AudioFile(make_wav("tiny.wav", np.ones(8)))
    b = AudioFile(make_wav("end.wav", np.zeros(48000)))
    with SegmentedSound([a, b], [0, 48000]) as sound:
        request = OverviewRequest(sound, 0, 96000, 2, nfft=64)
        job = progressive_overview(request)
        assert job.run(lambda: False)
        assert job.status().done and job.status().sampled
        assert request.coverage[0] == Extent(0, 8)
        result = job.result()
        assert result.visited[0] and result.count[0] == 0


def test_gap_columns_use_half_open_edges_and_any_coverage(make_wav):
    a = AudioFile(make_wav("first.wav", np.ones(10)))
    b = AudioFile(make_wav("last.wav", np.ones(10)))
    with SegmentedSound([a, b], [0, 30], fill=0) as sound:
        request = OverviewRequest(sound, 0, 40, 4)
        assert request.gap_columns().tolist() == [False, True, True, False]
        assert request.covered_at(9.99)
        assert not request.covered_at(10)
        assert request.covered_at(30)
        assert not request.covered_at(40)
        # Both outside columns contain just half a frame of defined audio.
        narrow = OverviewRequest(sound, 9.5, 30.5, 3)
        assert narrow.gap_columns().tolist() == [False, True, False]


def test_empty_coverage_never_reads_or_invents_samples():
    from sound import Sound

    class Missing(Sound):
        def _read(self, start, stop, channels):
            pytest.fail("read inside a gap")

    with Missing(
        samplerate=48000, nframes=4800, nchannels=1, dtype="float32", coverage=[]
    ) as sound:
        request = OverviewRequest(sound, 0, 4800, 10)
        assert request.gap_columns().all()
        assert not request.covered_at(123)
        job = progressive_overview(request)
        assert job.run(lambda: False)
        assert not job.result().count.any()
