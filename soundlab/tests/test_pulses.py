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


def test_flatness_precedes_spacing_and_is_cached():
    x = bursts([100])
    x[1000] = 3  # a weaker but broadband impulse at 125 ms
    a = Analysis(ArraySound(np.column_stack([x, x * 0]), samplerate=FS))
    np.testing.assert_allclose(a.pulses.times[0], [0.1], atol=0.001)
    assert a.pulses.envelope.flatness_db is None
    filtered = a.get_pulses(min_flatness_db=-12)
    np.testing.assert_allclose(filtered.times[0], [0.125], atol=0.001)
    assert filtered.candidates[1] == ()
    tone, impulse = filtered.candidates[0]
    assert tone.status == "flatness" and tone.flatness_db < -12
    assert impulse.status == "accepted" and impulse.flatness_db > -1
    assert tone.prominence > impulse.prominence >= 0.3
    relaxed = a.get_pulses(min_flatness_db=tone.flatness_db)
    assert relaxed.envelope is filtered.envelope
    assert [c.status for c in relaxed.candidates[0]] == ["accepted", "spacing"]
    assert not filtered.envelope.flatness_db.flags.writeable


def test_flatness_uses_inclusive_band_and_same_periodic_hann():
    x = np.random.default_rng(42).normal(size=120)
    env = amplitude_envelope(x, FS, band=(250, 1500), include_flatness=True)
    power = abs(np.fft.rfft(x * np.hanning(121)[:-1], n=128)[4:25]) ** 2
    expected = 10 * np.log10(np.exp(np.log(power).mean()) / power.mean())
    np.testing.assert_allclose(env.flatness_db, [[expected]])


def test_filtered_peaks_respect_margins_and_silence():
    x = np.zeros(2720)
    x[[64, 176, 2560]] = [20, 1, 1]
    env = amplitude_envelope(
        x, FS, window_ms=16, target=(160, 2560), include_flatness=True
    )
    result = detect_pulses(env, min_flatness_db=-12)
    np.testing.assert_allclose(result.times[0], [0.002])
    assert len(result.candidates[0]) == 1
    assert np.isnan(env.flatness_db[100, 0])


def test_flatness_validation():
    plain = amplitude_envelope(bursts([50]), FS)
    for invalid in [True, np.inf, np.nan, 0.1]:
        with pytest.raises(ValueError, match="min_flatness_db"):
            detect_pulses(plain, min_flatness_db=invalid)
    with pytest.raises(ValueError, match="include_flatness"):
        detect_pulses(plain, min_flatness_db=-10)
    with pytest.raises(ValueError, match="two bins"):
        amplitude_envelope(bursts([50]), FS, band=(490, 510), include_flatness=True)


def test_beating_of_two_tones_is_rejected():
    t = np.arange(2400) / FS
    x = np.cos(2 * np.pi * 500 * t) + np.cos(2 * np.pi * 516 * t)
    a = Analysis(ArraySound(x, samplerate=FS))
    assert len(a.pulses.times[0]) >= 4
    filtered = a.get_pulses(min_flatness_db=-12)
    assert not len(filtered.times[0])
    assert len(filtered.candidates[0]) >= 4
    assert all(c.status == "flatness" for c in filtered.candidates[0])


def test_broadband_burst_on_fm_harmonics_with_echo():
    fs = 16000
    t = np.arange(fs) / fs
    # 400 Hz with 6 Hz modulation and 12 Hz peak deviation.
    phase = 2 * np.pi * 400 * t + 2 * np.sin(2 * np.pi * 6 * t)
    dry = sum(np.sin(k * phase) / k for k in range(1, 6))
    x = dry.copy()
    x[300:] += 0.9 * dry[:-300]
    x[8000 - 96 : 8000 + 96] += (
        np.random.default_rng(42).normal(size=192) * np.hanning(192) * 2
    )
    analysis = Analysis(ArraySound(x, samplerate=fs))
    plain = analysis.get_pulses(band=(250, 4000), prominence=0.1)
    filtered = analysis.get_pulses(
        band=(250, 4000), prominence=0.1, min_flatness_db=-12
    )
    assert len(plain.times[0]) > 5
    np.testing.assert_allclose(filtered.times[0], [0.5], atol=0.002)
