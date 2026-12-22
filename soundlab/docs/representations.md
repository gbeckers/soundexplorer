# Analytical spectrograms and peak frequencies

To measure a syllable, choose a target and compute its power spectral
density (PSD). This example makes a 100 ms tone at 3000 Hz.

```python
import numpy as np
import soundlab as sl
from soundlab.representations import spectrogram, peak_frequency

fs = 48_000
t = np.arange(4800) / fs
samples = np.sin(2 * np.pi * 3000 * t)
settings = sl.SpectrogramSettings(window_ms=10, hop_fraction=0.25)
spg = spectrogram(samples, samplerate=fs, settings=settings)
spectrum = spg.mean_spectrum()
peak = peak_frequency(spg, low=2000, high=8000)

assert spg.psd.shape == (37, 513, 1)
assert spectrum.psd.shape == (513, 1)
assert peak.values.shape == (37, 1)
assert np.all(peak.values == 3000)
```

The standalone function accepts a mono vector or an array shaped
`(frames, channels)`. Supply finite real amplitudes. Integer input is
taken literally, so use `Analysis` for the conversion of native PCM codes.
Arrays in the results are read-only float64 and survive closure of the source.

## Exact frame counts and custom windows

Use `spectrogram_from_frames` when a protocol specifies the window
coefficients, hop and FFT length in samples. For example, the following
analysis uses a symmetric Kaiser window and the tone above.

```python
from soundlab.representations import spectrogram_from_frames

window = np.kaiser(301, beta=8)
custom = spectrogram_from_frames(
    samples, samplerate=fs, window=window, hop_frames=75, fft_frames=511
)
assert custom.psd.shape == (60, 256, 1)
np.testing.assert_array_equal(custom.grid.coefficients(), window)
```

Supply a finite real vector of at least four coefficients with nonzero
energy. Its length determines the window duration. The integer hop must
be between one and the window length, inclusive. The FFT length can be
any integer at least as large as the window length. Set it equal to the
window length to disable padding. For an odd FFT length the final bin
lies below Nyquist and has a negative-frequency partner.

The grid stores a tuple of the supplied float64 coefficients in
`grid.window`. For the settings-based function this field holds the window
name. Both functions use the same complete windows, energy-centre times
and one-sided PSD scaling. For asymmetric windows the energy centre may
lie away from the midpoint. The transform uses the coefficients as supplied
without changing their symmetry or periodicity.

## Working with episodes

With [analysis episodes](episodes.md), you can reuse representations across
measurements. The example uses the same tone with 240 samples of context
on either side.

```python
from sound import ArraySound
from soundlab.features import contour_statistics, spectral_entropy

recording = ArraySound(np.pad(samples, 240), samplerate=fs)
episode = sl.Episode.from_recording(recording, 240, 5040, margin=240)
analysis = sl.Analysis(episode, settings=sl.AnalysisSettings(spectrogram=settings))

peak = analysis.get_peak_frequency(low=2000, high=8000)
stats = contour_statistics(peak.times, peak.values, duration=episode.duration)
assert stats.mean[0] == 3000
np.testing.assert_array_equal(analysis.spectrogram.psd, spg.psd)

mean_psd = analysis.spectrum
full_band_peak = analysis.peak_frequency
unpadded = analysis.spectrogram_unpadded
entropy = spectral_entropy(unpadded.psd, axis=unpadded.frequencyaxis)
assert entropy.shape == (37, 1)
```

For a recorded event, use `Episode.from_annotation(recording, annotation)`.
The time interval selects samples. The analysis retains every channel and
searches the full frequency range unless you specify limits. Neither the
annotation band nor the margins enter the transform. A gap in the target
prevents measurement even if a numeric fill is available.

Asking for a contour computes the default spectrogram once. Changing the
search band reuses it. For another grid, use
`analysis.get_spectrogram(sl.SpectrogramSettings(window_ms=20))`.
Settings resolving to identical grids share a cached result. Use
`peak_frequency(other_spg)` for a contour on an alternative grid.

FFT work is divided into blocks. The complete target and derived arrays
still occupy memory, including a temporary copy when freezing a result.
Process individual events and release their analyses when finished.

## Window placement and times

The browser uses the fixed grid of `sound.Spectrogram` and can show partial
windows at boundaries. Soundlab centres complete windows inside the target.
A target shorter than one window raises `ValueError`.

Inspect `settings.resolve(samplerate=fs)` or `spg.grid` for the effective
sample rate, window name and sample counts. The physical duration
(default 10 ms) is rounded to a whole window length W, then the hop
fraction (default 0.25) times W is rounded to a hop H. Ties round to
even. W must be at least four samples and H between one and W.

For N samples there are `1 + (N - W) // H` windows. The first starts
at `((N - W) % H) // 2`. An odd leftover sample goes to the right.
The time in seconds is the window start plus its energy centre
`sum(n * w[n]**2) / sum(w[n]**2)`, divided by the effective sample rate.
Sample zero is the first target sample.

The default `hann`, plus `hamming` and `blackman`, use periodic tapers.
`boxcar` is rectangular. For `gaussian_praat`, W is the full physical
length, twice the effective duration in Praat's convention. With
`u = (n - (W - 1)/2) / W`, its coefficients are
`(exp(-48*u**2) - exp(-12)) / (1 - exp(-12))`.
Inspect the taper with `spg.grid.coefficients()`.

## Power and frequency

The PSD has axes **time, frequency, channel**. For the unscaled DFT X
of a window multiplied by its taper w, each bin starts with
`abs(X[k])**2 / (fs * sum(w**2))`. Positive bins are doubled except for
Nyquist when the FFT length is even. The mean is retained. Summing over
frequency and multiplying by the bin spacing gives the window-weighted
mean square `sum((x*w)**2) / sum(w**2)`.

The mean spectrum averages these PSDs across windows, preserving units
of squared amplitude per Hz. The spectrum has axes frequency and channel.
`Analysis` uses uncalibrated amplitudes.

By default the FFT length is the smallest power of two covering the
window and giving bin spacing at most 50 Hz. Padding samples the spectrum
more densely without improving the resolving power of the window.
Use `max_bin_spacing=None` or `analysis.spectrogram_unpadded` to keep
the FFT length equal to W, especially for comparisons of entropy and
flatness. See [Numerical features](features.md).

## Named axes

Use the read-only axis properties on the representation you are reducing.
For example, `spg.psd.mean(axis=spg.timeaxis)` gives the PSD in
`spg.mean_spectrum().psd`. Frequency becomes axis 0 in that spectrum.

| Array | `timeaxis` | `frequencyaxis` | `channelaxis` |
|---|---|---|---|
| `Spectrogram.psd` | 0 | 1 | 2 |
| `Spectrum.psd` | — | 0 | 1 |
| `Contour.values` | 0 | — | 1 |

Mono results retain the channel axis. In `sound.SpectrogramBlock` an
integer channel selector drops it, giving `channelaxis=None`. Block power
is squared peak amplitude and has different scaling from PSD.

## Comparing with Notelab

[Notelab](https://github.com/gbeckers/notelab/blob/main/docs/measure_calculation.md#spectrogram-sp)
supplies the preprocessed note samples, window coefficients, hop and
FFT length to `spectrogram_from_frames`. To compare arrays, match those
inputs and the effective sample rate first.

Soundlab's read-only `spg.psd` and Notelab's writable `spg.Pxx` both
use `(time, frequency, channel)`. Compare them directly, without swapping
axes. Both expose `spg.frequencyaxis` for per-frame reductions.
For entropy and
flatness compare the unpadded grids. Notelab also uses Soundlab's
[feature functions](features.md) for weighted statistics and contour
summaries. Its [measurement definitions](https://github.com/gbeckers/notelab/blob/main/docs/measure_definitions.md)
specify the reported columns and handling of failed measurements.

## Interpreting a peak

Each contour row gives the frequency in Hz of the largest PSD bin per
channel. Bounds include bin centres at either endpoint. A range containing
no bins raises `ValueError`. Equal positive maxima select the lowest
frequency. A positive maximum at DC gives 0 Hz. If every bin in the search
band is zero, the estimate is NaN. No threshold is applied to weak signals.

The peak can follow a harmonic, an interfering species or background noise.
Each window is evaluated independently, without interpolation, smoothing
or fundamental frequency estimation.
