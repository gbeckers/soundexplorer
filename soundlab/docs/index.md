# Soundlab

Soundlab is a Python library for bioacoustic analysis. Find the boundaries
of a call, split a trill into syllables, or measure how the strongest
frequency changes during a sound. Work in a script or Jupyter notebook
without Qt. An optional desktop application lets you annotate songs and
review individual syllables.

## Measure a sound

[Install Soundlab](installing.md) and try this example in Python.
A 100 ms tone at 3000 Hz gives us a signal with a known frequency.

```python
import numpy as np
from sound import ArraySound
from soundlab import Analysis
from soundlab.features import contour_statistics

fs = 48_000
t = np.arange(4800) / fs
tone = ArraySound(np.sin(2 * np.pi * 3000 * t), samplerate=fs)
analysis = Analysis(tone)

peak = analysis.peak_frequency
stats = contour_statistics(peak.times, peak.values, duration=analysis.episode.duration)
print(stats.mean[0])  # 3000.0 Hz on channel 0
```

`Analysis` computes a spectrogram when you ask for the peak contour.
Each window contributes the frequency of its strongest spectral bin.
Here the tone falls exactly on a bin. In a recording the strongest bin
might belong to another animal. Try [measuring a call in the presence
of a louder sound](analysis.md) to see how the search band affects the result.

## Choose a starting point

- **I have a recording and annotations.** [Measure labelled intervals](annotations.md)
  and keep each measurement linked to its annotation.
- **I have a rough selection.** [Find one event or split a sequence](detection.md)
  and [inspect the method](segmentation.md).
- **My call contains repeated bursts.** [Inspect the amplitude envelope and measure pulses](pulses.md).
- **I have NumPy arrays.** Compute [spectrograms and peak contours](representations.md)
  or [summarize spectra, distributions and contours](features.md) directly.
- **I want to work visually.** [Review songs and label syllables](lab.md)
  with the desktop application.

See the [Python API](api.md) and [release notes](releases.md).

:::{note}
Soundlab is in alpha. Algorithms, settings and file formats may change.
Record the package versions and analysis settings when reporting results.
:::

```{toctree}
:caption: Getting started
:maxdepth: 2

installing
analysis
annotations
```

```{toctree}
:caption: Representations and features
:maxdepth: 2

episodes
representations
pulses
features
```

```{toctree}
:caption: Finding acoustic events
:maxdepth: 2

detection
segmentation
boundaries
```

```{toctree}
:caption: Optional desktop application
:maxdepth: 2

lab
```

```{toctree}
:caption: Reference
:maxdepth: 2

api
releases
```
