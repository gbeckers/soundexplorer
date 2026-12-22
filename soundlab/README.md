# Soundlab

Soundlab is a Python library for bioacoustic analysis. Given a rough time
interval and frequency band, it can refine the boundaries of one call or
split a trill into syllables. It uses [sound](https://github.com/gbeckers/sound)
to read recordings and store annotations.

## Installation

For scripts and notebooks, install the library with Python 3.12 or newer.

```sh
python -m pip install soundlab
```

This installs NumPy and `sound>=0.3.0,<0.4`. You can run the examples
below without Qt. For interactive annotation, see the optional desktop
application below.

## In Python

Use `snap` and `split` for boundary estimates, or `snapped` and `split_into`
for annotations that record how the estimates were made. This example looks
for events between 12 and 13 seconds in the first channel of a recording.

```python
from sound import Annotation, open_sound
from soundlab import split_into

with open_sound("night.wav") as recording:
    box = Annotation.of(recording, 12, 13, seconds=True, channel=0)
    for event in split_into(recording, box):
        print(event.start, event.stop)  # frame indices
```

## Analysis episodes

Use `Episode` to keep a target interval and its surrounding audio together.
The example keeps up to 480 frames on each side and copies the excerpt
into memory before closing the recording.

```python
from sound import open_sound
from soundlab import Analysis, Episode

with open_sound("night.wav") as recording:
    call = Episode.from_recording(recording, 12000, 18000, margin=480).materialize()

if call.target_complete:
    analysis = Analysis(call)
    samples = analysis.waveform  # target only, shaped (frames, channels)
```

`Analysis` caches read-only float64 amplitudes on demand. Use
`analysis.waveform_with_margins` for the whole excerpt. Both properties
require complete coverage of the requested interval.

Episodes use `Sound.slice_frames()` and `Sound.materialize()` from
`sound` 0.3.0. See the [episode guide](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/episodes.md).

Use `analysis.spectrogram`, `analysis.spectrum` and `analysis.peak_frequency`
for the target's time-frequency distribution, mean spectrum and peak
contour. The [analytical spectrogram guide](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/representations.md)
also shows how to use the standalone functions with NumPy arrays.

## Numerical features

Use [`soundlab.features`](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/features.md) to measure spectral entropy
and flatness, summarize weighted distributions or describe changes in a
frequency contour. These functions accept arrays directly.

## Optional desktop application

The `gui` extra installs Sound Explorer and Qt alongside the analysis library.
Sound Explorer requires `sound>=0.3.1,<0.4` for export safety.

```sh
python -m pip install "soundlab[gui]"
soundlab recording.wav
```

Open a recording or a folder to review, label and correct events in
Sound Explorer. See the [installation guide](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/installing.md)
for both options.

**In development.** Algorithms and settings may change between versions.
Automatic annotations retain their search region, settings, measured
background and method version.

BSD 3-clause license. See LICENSE.
