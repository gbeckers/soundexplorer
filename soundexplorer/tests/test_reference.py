"""Known waveform landmarks, independent of the browser and its FFT grid."""

import numpy as np
import pytest

from soundexplorer._reference import ReferenceSound


@pytest.fixture(scope="module")
def samples():
    sound = ReferenceSound()
    assert (sound.samplerate, sound.nframes, sound.nchannels) == (48000, 480000, 2)
    data = sound.read_frames()
    assert np.abs(data).max() == 0.5
    np.testing.assert_array_equal(data, ReferenceSound().read_frames())
    return data


def test_impulses_silence_and_channel_delay(samples):
    np.testing.assert_array_equal(samples[:432000, 0], samples[:432000, 1])
    assert np.flatnonzero(samples[:28800, 0]).tolist() == [24000]
    assert samples[24000, 0] == 0.5
    assert not samples[43200:48000].any()
    train = samples[288000:336000, 0]
    np.testing.assert_array_equal(np.flatnonzero(train), np.arange(10) * 4800)
    np.testing.assert_array_equal(train[::4800], [0.5, -0.5] * 5)
    for channel, index in enumerate((468000, 468048)):
        assert np.flatnonzero(samples[456000:, channel]).tolist() == [index - 456000]
        assert samples[index, channel] == 0.5


def test_tones_and_levels(samples):
    # A rectangular 100 ms slice in each steady part gives exact 10 Hz bins.
    def check(ms, frequencies, amplitude, channel=0):
        part = samples[ms * 48 : ms * 48 + 4800, channel]
        peaks = abs(np.fft.rfft(part.astype(float))) / 2400
        expected = np.zeros_like(peaks)
        expected[np.array(frequencies) // 10] = amplitude
        np.testing.assert_allclose(peaks, expected, atol=2e-8)

    check(700, [1050], 0.5)
    check(1500, [1000], 0.5)
    check(2500, [6000], 0.5)
    check(3500, [18000], 0.5)
    check(4500, [1000, 2000, 4000, 8000, 16000], 0.1)
    for i in range(4):
        check(7050 + 250 * i, [3000], 0.5 / 10**i)
        assert not samples[(7200 + 250 * i) * 48 : (7250 + 250 * i) * 48].any()
    check(8500, [4000, 4200], 0.25)
    check(9200, [2000], 0.5)
    check(9200, [8000], 0.5, channel=1)


def test_boundaries_and_sweep(samples):
    assert samples[48000, 0] == 0.5  # abrupt cosine
    assert samples[95999, 0] == pytest.approx(0.5 * np.cos(np.pi / 24))
    assert samples[96000, 0] == samples[143999, 0] == 0
    assert samples[96120, 0] == pytest.approx(0.25)  # halfway up the ramp
    # Count rising zero crossings over 100 ms centred at three known times.
    for centre, cycles in [(252000, 600), (264000, 1000), (276000, 1400)]:
        piece = samples[centre - 2400 : centre + 2401, 0]
        assert np.count_nonzero((piece[:-1] < 0) & (piece[1:] >= 0)) == cycles
