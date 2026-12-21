"""Complete overviews use the Sound's fixed time grid."""

import numpy as np
import pytest

import sound
from sound import AudioFile, SegmentedSound
from soundexplorer.overview import (
    OverviewRequest,
    complete_overview,
    progressive_overview,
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


@pytest.mark.parametrize("length", [64, 65])
def test_progressive_short_view_uses_complete_grid_with_gaps(make_wav, length):
    a = AudioFile(make_wav("a.wav", np.full(1200, 12000)))
    b = AudioFile(make_wav("b.wav", np.full(1980, -4000)))
    with SegmentedSound([a, b], [0, 2048], fill=-1) as src:
        request = OverviewRequest(src, 16.25, 4000.5, 4, nfft=length, padding=2)
        full = complete_overview(request)
        auto = progressive_overview(request)
        assert not auto.status().sampled
        assert auto.status().hop_frames == 16
        assert auto.run(lambda: False) and full.run(lambda: False)
        result, expected = auto.result(), full.result()
        np.testing.assert_array_equal(result.count, expected.count)
        np.testing.assert_array_equal(result.sample_count, expected.sample_count)
        for key in ("mean", "peak", "low", "high"):
            np.testing.assert_array_equal(
                getattr(result.channels[0], key), getattr(expected.channels[0], key)
            )


@pytest.mark.parametrize("length", [64, 65])
def test_sampled_windows_are_distinct_grid_rows_and_match_direct_power(
    make_wav, length, monkeypatch
):
    rng = np.random.default_rng(42)
    data = rng.integers(-30000, 30000, (19000, 2))
    with AudioFile(make_wav("both.wav", data)) as src:
        r = OverviewRequest(src, 16.25, 18560.5, 7, (1, 0), length, 2)
        spec = sound.Spectrogram(src, window_frames=length, padding=2)
        direct = spec.read_frames(channels=r.channels)
        power = direct.power
        observed = []
        original = sound.Spectrogram.read_rows

        def record(self, *args, **kwargs):
            block = original(self, *args, **kwargs)
            observed.extend(block.centres)
            return block

        monkeypatch.setattr(sound.Spectrogram, "read_rows", record)
        job = progressive_overview(r)
        assert not observed
        assert job.status().sampled and job.status().windows_per_column == 32
        assert job.run(lambda: False)
        assert job.status().done and job.status().progress == 1
        result = job.result()
        assert len(set(observed)) == len(observed) == 32 * r.width
        selected = np.isin(direct.centres, observed)
        for i, (left, right) in enumerate(zip(r.edges[:-1], r.edges[1:], strict=True)):
            in_column = (direct.centres >= left) & (direct.centres < right)
            rows = np.flatnonzero(selected & in_column)
            assert result.count[i] == len(rows) == 32
            # Each of the 32 disjoint groups contributes exactly once.
            boundaries = (
                np.arange(33) * in_column.sum() // 32 + np.flatnonzero(in_column)[0]
            )
            assert np.all((boundaries[:-1] <= rows) & (rows < boundaries[1:]))
            for k, channel in enumerate(result.channels):
                np.testing.assert_allclose(
                    channel.mean[i], power[rows, :, k].mean(axis=0)
                )
                np.testing.assert_array_equal(
                    channel.peak[i], power[rows, :, k].max(axis=0)
                )
        first = observed.copy()
        observed.clear()
        assert progressive_overview(r).run(lambda: False)
        assert observed == first


def test_sampling_threshold_and_native_dc_nyquist(make_wav):
    samples = np.tile([192, 128], 5000)
    with AudioFile(make_wav("codes.wav", samples, bits=8), dtype="native") as src:

        def scan(rows):
            return progressive_overview(
                OverviewRequest(src, 1024, 1024 + 16 * rows, 1, nfft=64)
            )

        assert not scan(64).status().sampled
        job = scan(65)
        assert job.status().sampled
        assert job.run(lambda: False)
        channel = job.result().channels[0]
        np.testing.assert_allclose(channel.mean[0, [0, -1]], [0.25**2, 0.25**2])
        assert channel.low[0] == 0
        assert channel.high[0] == 0.5
        assert 0 < job.result().sample_count[0] <= 65 * 16


def test_sampled_preview_cancels_without_mutating_previous_results(make_wav):
    with AudioFile(make_wav("preview.wav", np.arange(200000) % 20000)) as src:
        job = progressive_overview(OverviewRequest(src, 0, 200000, 100, nfft=64))
        previews = []

        def stop():
            if job.status().ready and not previews:
                snapshot = job.result()
                previews.append((snapshot, snapshot.channels[0].mean.copy()))
            return job.status().progress >= 2 / 32

        assert not job.run(stop)
        assert not job.status().done
        preview, original = previews[0]
        assert preview.visited.all() and np.all(preview.count == 1)
        np.testing.assert_array_equal(preview.channels[0].mean, original)
        assert np.all(job.result().count == 2)


@pytest.mark.parametrize("length", [64, 65])
def test_batched_overview_matches_individual_reads_across_gaps(
    make_wav, monkeypatch, length
):
    rng = np.random.default_rng(42)

    def segment(name, size):
        # Strictly positive so artificial boundary zeros would affect minima.
        data = rng.integers(1, 2**23, (size, 2))
        return AudioFile(make_wav(name, data, bits=24), dtype="native")

    with SegmentedSound(
        [segment("a.wav", 4001), segment("b.wav", 7973)], [0, 8007]
    ) as src:
        request = OverviewRequest(src, 0.25, src.nframes - 0.25, 13, (1, 0), length, 2)
        reads = 0
        original = src._read

        def counted(*args, **kwargs):
            nonlocal reads
            reads += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(src, "_read", counted)
        fast = progressive_overview(request)
        assert fast.status().sampled and fast.run(lambda: False)
        result = fast.result()
        assert reads == result.count.sum()
        assert np.any(result.count == 0) and np.any(result.count == 32)

        # Independently read each selected spectrum and the actual PCM samples
        # in its stratum, clipping at the contiguous extent around the centre.
        spec = sound.Spectrogram(src, window_frames=length, padding=2)

        def individual(batch, rows, starts, stops):
            updates = []
            for col in batch:
                anchor = int(rows[col]) * spec.grid.hop_frames
                block = spec.read_frames(anchor, 1, request.channels)
                if not block.valid[0]:
                    continue
                extent = next(e for e in src.coverage if e.start <= anchor < e.stop)
                lo = max(starts[col], block.starts[0], extent.start)
                hi = min(stops[col], block.starts[0] + length, extent.stop)
                samples = src.read_frames(lo, hi - lo, request.channels) / 2**23
                low, high = samples.min(axis=0), samples.max(axis=0)
                updates.append((col, (block.power[0], len(samples), low, high)))
            return updates

        slow = progressive_overview(request)
        monkeypatch.setattr(slow, "_sample_batch", individual)
        assert slow.run(lambda: False)
        reference = slow.result()
        for key in ("count", "sample_count", "visited"):
            np.testing.assert_array_equal(getattr(result, key), getattr(reference, key))
        for actual, expected in zip(result.channels, reference.channels, strict=True):
            assert (actual.low[result.sample_count > 0] > 0).all()
            for key in ("low", "high", "mean", "peak"):
                np.testing.assert_allclose(
                    getattr(actual, key), getattr(expected, key), rtol=1e-13, atol=1e-15
                )


def test_sparse_scan_cancels_between_bounded_batches(monkeypatch):
    batches = []
    original = sound.Spectrogram.read_rows

    def observe(self, rows, channels, *, return_samples):
        assert return_samples
        batches.append(len(rows))
        return original(self, rows, channels, return_samples=return_samples)

    monkeypatch.setattr(sound.Spectrogram, "read_rows", observe)
    with sound.Silence(nframes=10**9, samplerate=48000) as src:
        job = progressive_overview(OverviewRequest(src, 0, src.nframes, 129))
        assert not job.run(lambda: len(batches) == 2)
        assert batches == [64, 64]
        assert not job.status().done
        assert job.result().visited.sum() == 64
