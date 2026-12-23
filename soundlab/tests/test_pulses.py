"""Amplitude envelopes and pulses on signals with known structure."""

import numpy as np
import pytest

from sound import ArraySound
from soundlab import Analysis, Episode
from soundlab.features import pulse_statistics
from soundlab.representations import amplitude_envelope, detect_pulses

FS = 8000


def bursts(centres, *, margin=0):
    """Twelve-ms bursts at the given milliseconds of a 300-ms target."""
    x = np.zeros(2400 + 2 * margin)
    burst = np.hanning(96) * np.sin(2 * np.pi * 350 * np.arange(96) / FS)
    for centre in centres:
        i = margin + 8 * centre - 48
        x[i : i + len(burst)] += burst
    return x


def test_band_amplitude_matches_parseval():
    # 8 ms at 8 kHz gives a 64-point transform and 125 Hz bin spacing.
    # A periodic Hann puts the entire 1 kHz tone in the three inclusive bins.
    t = np.arange(800) / FS
    x = np.column_stack([np.cos(2 * np.pi * f * t) for f in (1000, 2500)])
    env = amplitude_envelope(x, FS, window_ms=8, band=(875, 1125))
    assert env.values.shape == (93, 2)
    assert (env.timeaxis, env.channelaxis) == (0, 1)
    np.testing.assert_allclose(env.times, (np.arange(93) + 4) / 1000)
    # Parseval: sum of PSD bins = weighted mean square / bin spacing.
    np.testing.assert_allclose(env.values[:, 0], np.sqrt(0.5 / 125))
    np.testing.assert_allclose(env.values[:, 1], 0, atol=1e-13)
    for a in (env.times, env.values):
        with pytest.raises(ValueError):
            a.setflags(write=True)


def test_analysis_caches_envelope_separately_from_peak_criteria():
    sound = ArraySound(bursts([50, 75, 150]), samplerate=FS)
    analysis = Analysis(sound)
    env = analysis.amplitude_envelope
    assert env.values.shape == (286, 1)
    assert analysis.pulses.envelope is env
    assert analysis.pulses is analysis.get_pulses()
    assert len(analysis.pulses.times[0]) == 2
    close = analysis.get_pulses(min_interval_ms=20)
    assert close.envelope is env
    np.testing.assert_allclose(close.times[0], [0.05, 0.075, 0.15], atol=0.001)
    assert not close.times[0].flags.writeable
    assert analysis.get_pulses(band=(0, 1500)).envelope is not env
    analysis.clear_cache()
    assert analysis.amplitude_envelope is not env


def test_short_and_silent_targets():
    with pytest.raises(ValueError, match="shorter"):
        amplitude_envelope(np.zeros(119), FS)
    for n in (120, 800):
        result = detect_pulses(amplitude_envelope(np.zeros((n, 2)), FS))
        assert [len(t) for t in result.times] == [0, 0]


def test_statistics_per_channel():
    stats = pulse_statistics([[], [0.1], [0.125, 0.375], [0.125, 0.25, 0.625]])
    np.testing.assert_array_equal(stats.count, [0, 1, 2, 3])
    np.testing.assert_allclose(stats.rate, [np.nan, np.nan, 4, 4])
    np.testing.assert_allclose(stats.interval_sd, [np.nan, np.nan, np.nan, 0.125])
    for invalid in ([1, 1], [1, 0], [1, np.nan]):
        with pytest.raises(ValueError):
            pulse_statistics([invalid])


@pytest.mark.parametrize("rate", [8000, 22050, 44100, 48000])
def test_unaligned_context_keeps_target_grid(rate):
    x = np.random.default_rng(42).normal(size=(rate // 3, 2))
    start, stop = 613, len(x) - 109
    plain = amplitude_envelope(x[start:stop], rate)
    extended = amplitude_envelope(x, rate, target=(start, stop))
    offset = np.searchsorted(extended.times, plain.times[0])
    rows = slice(offset, offset + len(plain.times))
    np.testing.assert_array_equal(plain.times, extended.times[rows])
    np.testing.assert_array_equal(plain.values, extended.values[rows])


def test_episode_margins_are_opt_in():
    x = bursts([6, 100, 200, 294], margin=160)
    a = Analysis(Episode(ArraySound(x, samplerate=FS), 160, len(x) - 160))
    np.testing.assert_allclose(a.pulses.times[0], [0.1, 0.2], atol=0.001)
    extended = a.get_pulses(use_margins=True)
    assert extended.envelope is a.get_amplitude_envelope(use_margins=True)
    assert extended.envelope.times[0] < 0 and extended.envelope.times[-1] > 0.3
    np.testing.assert_allclose(extended.times[0], [0.006, 0.1, 0.2, 0.294], atol=0.001)


def test_loud_context_does_not_compete_for_spacing_or_set_threshold():
    x = bursts([-18, 12, 100, 200, 294, 318], margin=320)
    x[:320] *= 20
    x[-320:] *= 20
    env = amplitude_envelope(x, FS, target=(320, 2720))
    np.testing.assert_allclose(
        detect_pulses(env).times[0], [0.012, 0.1, 0.2, 0.294], atol=0.001
    )


def test_outside_burst_contributes_to_overlapping_windows():
    x = bursts([-6, 100, 200], margin=160)
    assert not x[160:800].any()
    env = amplitude_envelope(x, FS, target=(160, 2560))
    assert env.values[np.searchsorted(env.times, 0), 0] > 0
    np.testing.assert_allclose(detect_pulses(env).times[0], [0.1, 0.2], atol=0.001)


def test_peak_at_start_counts_and_peak_at_stop_does_not():
    x = np.zeros(2720)
    x[[160, 2560]] = 1
    env = amplitude_envelope(x, FS, target=(160, 2560), window_ms=16)
    np.testing.assert_array_equal(detect_pulses(env).times[0], [0.0])


def test_missing_left_margin_is_not_padded():
    x = bursts([6, 100, 200, 294], margin=160)[160:]
    env = amplitude_envelope(x, FS, target=(0, 2400))
    np.testing.assert_allclose(
        detect_pulses(env).times[0], [0.1, 0.2, 0.294], atol=0.001
    )
