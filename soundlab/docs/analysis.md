# Your first acoustic analysis

Suppose a bird calls near 3000 Hz while a louder sound is present at
6000 Hz. What will a peak frequency measurement tell you? We can try
both sounds together and check the answer against the frequencies we put in.

Run the blocks in order in a Python interpreter or a notebook. The example
uses only the [Python installation](installing.md#python-library).

## Choose the target

Make a 200 ms mono recording. The louder sound lasts throughout. The
quieter tone occupies the middle 100 ms.

```python
import numpy as np
from sound import ArraySound
from soundlab import Analysis, Episode

fs = 48_000
t = np.arange(9600) / fs
samples = 0.6 * np.sin(2 * np.pi * 6000 * t)
samples[2400:7200] += 0.2 * np.sin(2 * np.pi * 3000 * t[2400:7200])
recording = ArraySound(samples, samplerate=fs)

call = Episode.from_recording(recording, 2400, 7200, margin=480)
analysis = Analysis(call)
assert analysis.waveform.shape == (4800, 1)
assert analysis.waveform_with_margins.shape == (5760, 1)
```

The `sound` library supplies the samples and sample rate. An
[episode](episodes.md) identifies which frames to measure. Frame 2400
is included and frame 7200 is excluded. We kept 10 ms of context on
each side. Only the target enters the spectrogram.

`Analysis` reads data on demand and keeps results for reuse. Passing a
whole recording to `Analysis` selects all of it. For long recordings,
select an episode first to bound memory use.

## Compare two searches

```python
full = analysis.peak_frequency
restricted = analysis.get_peak_frequency(low=2000, high=4000)
assert np.all(full.values == 6000)
assert np.all(restricted.values == 3000)
```

Both searches use the same spectrogram. The second considers only bins
whose centres lie between 2000 and 4000 Hz, inclusive. The quieter tone
now supplies the largest peak in every window. These bounds illustrate
a choice you would need to justify for your own recordings.

A contour gives one estimate per window and channel. Times are seconds
from the **target start**. To locate these estimates on the recording
timeline, add `call.source_start / call.samplerate` to `restricted.times`.

## From samples to measurements

| Result | What it contains | Shape in this example |
|---|---|---|
| `analysis.waveform` | Uncalibrated amplitudes, frames by channels | (4800, 1) |
| `analysis.spectrogram.psd` | Power spectral density, time by frequency by channel | (37, 513, 1) |
| `analysis.spectrum.psd` | Density averaged over windows, frequency by channel | (513, 1) |
| `restricted.values` | Peak frequencies in Hz, time by channel | (37, 1) |

A feature summarizes a representation. For example, take the mean of
the window peaks and the change from the first observed peak to the last.

```python
from soundlab.features import contour_statistics

stats = contour_statistics(restricted.times, restricted.values, duration=call.duration)
assert stats.mean[0] == 3000
assert stats.delta[0] == 0
```

Averaging peak frequencies and finding the peak of an average spectrum
answer different questions. If two frequencies alternate, their mean
can lie between them even if neither peak ever occurs at that frequency.

## Change the time grid

```python
from soundlab import SpectrogramSettings
from soundlab.representations import peak_frequency

grid = analysis.spectrogram.grid
assert (grid.window_frames, grid.hop_frames, grid.fft_frames) == (480, 120, 1024)
longer = analysis.get_spectrogram(SpectrogramSettings(window_ms=20))
other = peak_frequency(longer, low=2000, high=4000)
assert (len(restricted.times), len(other.times)) == (37, 17)
```

Doubling the window duration also doubles the hop here because the hop
is a fraction of the window. Fewer complete windows fit inside the call.
`get_spectrogram` leaves the default grid unchanged. To change the defaults
for a new analysis, use `analysis.with_settings(AnalysisSettings(...))`
with `AnalysisSettings` from `soundlab`.

## Working directly with arrays

With finite real amplitudes and a sample rate you can bypass the recording
and episode objects. The standalone functions use the same calculations.

```python
from soundlab.representations import spectrogram

spg = spectrogram(samples[2400:7200], samplerate=fs)
np.testing.assert_array_equal(spg.psd, analysis.spectrogram.psd)
```

The standalone function takes integer values literally. For native PCM
recordings use [Analysis for amplitude conversion](episodes.md#analyse-an-episode).
See [spectral estimation](representations.md) for the numerical conventions
and [features](features.md) for missing observations and units.

## Which spectrogram should I use?

- For a grid anchored to the start of a sound and blockwise access, use
  [sound.Spectrogram](https://github.com/gbeckers/sound/blob/main/docs/spectrogram.md).
  Its `power` values are squared one-sided peak amplitudes. They have
  different units from Soundlab's `psd`.
- For visual inspection, the [Sound Explorer browser](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/browser.md)
  can sample the grid in a long view. Its selection measurements use
  selection-relative windows, subtract local means and can sample long selections.
- For a finite event, Soundlab centres complete windows inside the target,
  retains the mean and reports one-sided density in squared amplitude per Hz.
  Peak frequency follows the strongest bin, which may be a harmonic.
- For a [Notelab study](https://github.com/gbeckers/notelab/blob/main/docs/measure_definitions.md#the-spectrogram),
  the measurement spectrogram uses [Soundlab's transform](representations.md#comparing-with-notelab)
  with the study's preprocessing and grid settings.
- For [finding event boundaries](segmentation.md), Soundlab uses a separate
  relative band level with its own window, smoothing and background settings.

These choices can give different results for the same recording. Report the
method and resolved grid alongside a measurement.
