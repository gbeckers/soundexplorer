# Amplitude envelopes and pulses

A pulse here is a burst of energy within a vocalization. To see which bursts
the detector can resolve, inspect the amplitude envelope alongside the pulse
times. Install the [pulse tools](installing.md#pulse-tools) first.

## Try a call with four bursts

The first and last bursts of this synthetic call peak 6 ms from the edges.
The recording also contains 20 ms of silence on each side.

```python
import numpy as np
from sound import ArraySound
from soundlab import Analysis, Episode
from soundlab.features import pulse_statistics
from soundlab.representations import detect_pulses

fs = 8000
samples = np.zeros(2720)
burst = np.hanning(96) * np.sin(2 * np.pi * 350 * np.arange(96) / fs)
for centre_ms in (6, 100, 200, 294):
    centre = 160 + centre_ms * 8
    samples[centre - 48 : centre + 48] += burst

episode = Episode(ArraySound(samples, samplerate=fs), start=160, stop=2560)
analysis = Analysis(episode)
envelope = analysis.amplitude_envelope
print(envelope.times[:3])    # seconds from the start of the target
print(envelope.values[:3, 0])
assert len(analysis.pulses.times[0]) == 2
```

By default every window lies within the target. Here the first window centre
is at 7.5 ms and the last at 292.5 ms. A peak needs lower values on both
sides, so the first and last bursts are missed. Including margins in an
episode alone does not change the result.

## Use neighbouring audio

```python
extended = analysis.get_amplitude_envelope(use_margins=True)
pulses = detect_pulses(extended, min_interval_ms=40, prominence=0.3)
assert analysis.get_pulses(use_margins=True).envelope is extended
np.testing.assert_allclose(pulses.times[0], [.006, .1, .2, .294], atol=.001)
stats = pulse_statistics(pulses.times)
print(stats.count, stats.rate, stats.interval_sd)
assert stats.count[0] == 4
```

Only complete windows from the supplied audio are available. The grid
extends in whole hops, so all original windows stay at the same times.
A margin clipped by a recording boundary may be too short to reveal a
peak. There is no padding. The target must still accommodate one window.

Envelope times can be negative or extend past the target. Pulse times
are restricted to the half-open target interval, including time zero and
excluding the end. A nearby burst can contribute energy to a window
overlapping the target. Inspect the envelope when judging edge pulses.

## Window, band and units

```python
from soundlab.representations import amplitude_envelope

band = amplitude_envelope(samples, fs, target=(160, 2560),
                          window_ms=10, hop_ms=1, band=(150, 1000))
print(band.window_frames, band.hop_frames, band.fft_frames)
print(detect_pulses(band).times[0])
```

For arrays, pass a mono vector or `(frame, channel)` amplitudes.
An optional `target=(start, stop)` specifies frame indices within the
supplied array. Omit it to use the whole array as the target.

The periodic Hann window and hop default to 15 and 1 ms. Each rounds
independently to the nearest sample, ties to even. The FFT uses the
smallest power of two covering the window. At each window energy centre,
the envelope is the square root of the sum of the one-sided PSD bins
within the inclusive band in Hz. The default uses all bins. There is
no bin-width factor. This is the scale used by Notelab, with amplitude
units per square root Hz. Avoid comparing absolute values across FFT grids.

`values` has shape `(time, channel)`, even for mono. `pulses.times`
contains one vector per channel. Changing only prominence or minimum
interval in `analysis.get_pulses()` reuses the envelope.

## Peak criteria and statistics

SciPy's `find_peaks` processes channels independently. The default minimum
interval is 40 ms, rounded to the nearest whole hop with a minimum of one.
The default minimum prominence is 30% of the largest envelope value
centred inside the target in that channel. Peaks outside the target are
excluded before applying minimum spacing. Neighbouring audio still affects
overlapping windows and the valleys used to measure prominence.
A silent channel has no pulses. A long window can merge short bursts.

`pulse_statistics` accepts a sequence of increasing time vectors in seconds.
It gives one count, rate in Hz and population standard deviation of
intervals in seconds per channel. The rate is the number of intervals
divided by the time between the first and last pulse. It requires two
pulses. Interval deviation requires three. Missing values are NaN.

## Distinguish broadband pulses from beating tones

Two nearby tones can produce envelope peaks at their difference frequency.
If the pulses of interest are broadband, try a minimum spectral flatness.
Here two tones 16 Hz apart produce peaks about 62.5 ms apart.

```python
t = np.arange(2400) / fs
tones = np.cos(2*np.pi*500*t) + np.cos(2*np.pi*516*t)
beats = Analysis(ArraySound(tones, samplerate=fs))
assert len(beats.pulses.times[0]) >= 4
filtered = beats.get_pulses(min_flatness_db=-12)
for peak in filtered.candidates[0]:
    print(peak.time, peak.prominence, peak.flatness_db, peak.status)
assert len(filtered.times[0]) == 0
```

With a threshold, Soundlab first finds prominent peaks within the target.
At each peak it reads the flatness of the same Hann window and inclusive
frequency band used for the envelope. Only peaks at or above the threshold
compete for minimum spacing. The prominence reference still includes all
in-target frames, even a loud tonal peak. Candidate status is `accepted`,
`flatness` or `spacing`. Without a threshold (the default), SciPy applies
spacing before prominence as before, and `candidates` is empty.

For direct array use, pass `include_flatness=True` to `amplitude_envelope`
and `min_flatness_db` to `detect_pulses`. The read-only `flatness_db` array
has the same shape as the envelope. Changing the threshold in Analysis
reuses this array.

Flatness is ten times the base-10 logarithm of the geometric mean divided
by the arithmetic mean of the selected one-sided PSD bins (at least two).
Silence gives NaN and a zero bin in an otherwise occupied spectrum gives
negative infinity. Neither passes a finite threshold.

The example value of −12 dB is illustrative. Compare labelled calls at fixed
window, frequency band and sample rate. Background noise can raise flatness,
while a genuine pulse overlapping strong harmonics can fall below the cutoff.
