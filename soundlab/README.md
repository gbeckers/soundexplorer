# Soundlab

[![PyPI version](https://img.shields.io/pypi/v/soundlab.svg)](https://pypi.org/project/soundlab/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/soundlab.svg)](https://pypi.org/project/soundlab/)
[![GitHub CI status](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml/badge.svg)](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml)
[![Documentation status](https://app.readthedocs.org/projects/soundlab/badge/?version=latest)](https://soundlab.readthedocs.io/en/latest/)
[![License: BSD 3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](https://github.com/gbeckers/soundexplorer/blob/main/LICENSE)

Soundlab is a Python library for bioacoustic analysis. Compute spectrograms,
spectra and peak frequency contours, measure acoustic features, or split
a trill into syllables. Use [sound](https://github.com/gbeckers/sound)
to read recordings and store annotations. An optional desktop application
lets you annotate songs and review syllable boundaries.

Try [your first analysis](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/analysis.md)
with a synthetic call or [measure annotated calls](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/annotations.md)
in a recording.

> **Status: alpha.** `soundlab` is in daily use by the author, but API names,
> file formats, and behavior can still change between versions.

## Installation

For scripts and notebooks, install the library with Python 3.12 or newer.

```sh
python -m pip install soundlab
```

This installs NumPy and `sound>=0.3.0,<0.4`. You can run the examples
below without Qt. For interactive annotation, see the optional desktop
application below.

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

## Amplitude envelopes and pulses

Install the development checkout with `python -m pip install "./soundlab[pulses]"`
from the repository root. Inspect `analysis.amplitude_envelope` and
`analysis.pulses.times`, or [use neighbouring audio to resolve edge pulses](docs/pulses.md).

## Numerical features

Use [`soundlab.features`](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/features.md) to measure spectral entropy
and flatness, summarize weighted distributions or describe changes in a
frequency contour. These functions accept arrays directly.

## Finding events

[Find event boundaries](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/detection.md)
with `snap` and `split`, or `snapped` and `split_into`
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
