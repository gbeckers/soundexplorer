"""Complete overviews use the Sound's fixed time grid."""

import numpy as np
import pytest

import sound
from sound import AudioFile, SegmentedSound
from soundexplorer.overview import OverviewRequest, complete_overview

pytestmark = pytest.mark.skipif(
    not hasattr(sound, "Spectrogram"), reason="requires sound with Spectrogram"
)


@pytest.mark.parametrize("length", [64, 65])
def test_complete_matches_direct_reads_across_blocks(make_wav, length):
    data = np.random.default_rng(42).integers(-30000, 30000, (19000, 2))
    with AudioFile(make_wav("both.wav", data)) as src:
        request = OverviewRequest(src, 16.25, 18560.5, 7, (1, 0), length, 2)
        job = complete_overview(request)
        assert job.result() is None
        previews = []

        def observe():
            if job.status().ready and not previews:
                snapshot = job.result()
                previews.append((snapshot, snapshot.channels[0].mean.copy()))
            return False

        assert job.run(observe)
        before, original = previews[0]
        np.testing.assert_array_equal(before.channels[0].mean, original)
        assert not before.visited.all()
        assert job.status().done and job.status().progress == 1
        assert not job.status().sampled
        result = job.result()
        result.validate(request)
        assert result.visited.all()
        spec = sound.Spectrogram(src, window_frames=length, padding=2)
        direct = spec.read_frames(channels=request.channels)
        power = direct.power
        frames = np.arange(len(data))
        for i, (a, b) in enumerate(
            zip(request.edges[:-1], request.edges[1:], strict=True)
        ):
            rows = (direct.centres >= a) & (direct.centres < b)
            take = (frames >= a) & (frames < b)
            assert result.count[i] == rows.sum()
            assert result.sample_count[i] == take.sum()
            for k, channel in enumerate(result.channels):
                expected = power[rows, :, k]
                np.testing.assert_allclose(channel.mean[i], expected.mean(axis=0))
                np.testing.assert_array_equal(channel.peak[i], expected.max(axis=0))
                samples = data[take, request.channels[k]] / 32768
                assert channel.low[i] == samples.min()
                assert channel.high[i] == samples.max()


@pytest.mark.parametrize("bits", [8, 24])
def test_complete_native_samples_without_centres(make_wav, bits):
    scale = 2 ** (bits - 1)
    data = np.array([0, -scale, scale - 1, 0])
    path = make_wav("codes.wav", data + (128 if bits == 8 else 0), bits=bits)
    with AudioFile(path, dtype="native") as src:
        job = complete_overview(OverviewRequest(src, 1, 3, 4, nfft=64))
        assert job.run(lambda: False)
        result = job.result()
        assert not result.count.any()
        assert job.status().missed_extents == 1
        assert result.sample_count.tolist() == [1, 0, 1, 0]
        assert result.channels[0].low[0] == -1
        assert result.channels[0].high[2] == (scale - 1) / scale


def test_complete_keeps_short_island_in_mixed_column_and_skips_gap(make_wav):
    a = AudioFile(make_wav("a.wav", np.ones(3)))
    b = AudioFile(make_wav("b.wav", [32000]))
    with SegmentedSound([a, b], [0, 9], fill=-1) as src:
        job = complete_overview(OverviewRequest(src, 0, 10, 1, nfft=64))
        assert job.run(lambda: False)
        result = job.result()
        assert job.status().missed_extents == 1
        assert result.count.tolist() == [1]
        assert result.sample_count.tolist() == [4]
        assert result.channels[0].low[0] == 1 / 32768
        assert result.channels[0].high[0] == 32000 / 32768
        direct = sound.Spectrogram(src, window_frames=64).read_frames()
        np.testing.assert_array_equal(result.channels[0].mean, direct.power[:, :, 0])
        gap = complete_overview(OverviewRequest(src, 3, 9, 2))
        assert gap.run(lambda: False)
        assert gap.result().visited.all()
        assert not gap.result().sample_count.any()
        assert gap.status().missed_extents == 0


def test_complete_can_cancel_before_or_during_read(make_wav):
    with AudioFile(make_wav("long.wav", np.zeros(48000))) as src:
        request = OverviewRequest(src, 0, 48000, 20, nfft=64)
        job = complete_overview(request)
        assert not job.run(lambda: True)
        assert job.result() is None
        job = complete_overview(request)
        assert not job.run(lambda: job.status().ready)
        assert not job.status().done
        assert 0 < job.status().progress < 1
        assert 0 < job.result().sample_count.sum() < src.nframes


def test_complete_counts_sequence_silence_as_audio(make_wav):
    a = AudioFile(make_wav("a.wav", np.full(64, 1000)))
    b = AudioFile(make_wav("b.wav", np.full(64, -1000)))
    with SegmentedSound([a, b], [0, 192], kind="sequence") as src:
        job = complete_overview(OverviewRequest(src, 0, 256, 4, nfft=64))
        assert job.run(lambda: False)
        result = job.result()
        assert result.sample_count.tolist() == [64] * 4
        assert result.count.tolist() == [4] * 4
        assert result.channels[0].low[1:3].tolist() == [0, 0]
        assert result.channels[0].high[1:3].tolist() == [0, 0]
        # Centres near the edges of the silence still see the adjacent calls.
        assert result.channels[0].peak[1:3, 0].min() > 0


def test_complete_reads_bounded_blocks_and_preserves_a_single_impulse():
    class Impulse(sound.Sound):
        def _read(self, start, stop, channels):
            assert stop - start <= 256 * 16 + 64
            samples = np.zeros((stop - start, 1), dtype=np.float64)
            if start <= 4096 < stop:
                samples[4096 - start] = 1.5
            return samples

    with Impulse(samplerate=48000, nframes=48000, nchannels=1, dtype="float64") as src:
        job = complete_overview(OverviewRequest(src, 0, 48000, 1, nfft=64))
        assert job.run(lambda: False)
        result = job.result()
        assert result.channels[0].high[0] == 1.5
        assert result.sample_count[0] == 48000
        assert result.count[0] == 3000
