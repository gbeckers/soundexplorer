# soundexplorer and soundlab

[![GitHub CI status](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml/badge.svg)](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml)
[![License: BSD 3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](https://github.com/gbeckers/soundexplorer/blob/main/LICENSE)

**Sound Explorer**
[![PyPI version](https://img.shields.io/pypi/v/soundexplorer.svg)](https://pypi.org/project/soundexplorer/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/soundexplorer.svg)](https://pypi.org/project/soundexplorer/)
[![Documentation status](https://app.readthedocs.org/projects/soundexplorer/badge/?version=latest)](https://soundexplorer.readthedocs.io/en/latest/)

**Soundlab**
[![PyPI version](https://img.shields.io/pypi/v/soundlab.svg)](https://pypi.org/project/soundlab/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/soundlab.svg)](https://pypi.org/project/soundlab/)
[![Documentation status](https://app.readthedocs.org/projects/soundlab/badge/?version=latest)](https://soundlab.readthedocs.io/en/latest/)

Programs for scientists and nature recordists who work with audio recordings, built on the 
[sound](https://github.com/gbeckers/sound) library. This repository holds two Python packages:

- **soundexplorer**: browse folders of recordings, look at spectrograms and oscillograms of recordings of any length, 
  listen, measure times, frequencies and levels, describe recordings with sidecars, and mark what you find. It is meant 
  to stay small: efficient viewing of large collections of large recordings, without many analysis functions.
- **soundlab** is a Python library for bioacoustic analysis. Compute
  spectrograms and frequency contours, measure acoustic features or find
  the boundaries of calls in scripts and notebooks.
  The optional desktop application adds these tools to Sound Explorer.

> **Status: alpha.** The programs are in daily use by the author, but names, file formats and behavior can still 
> change between versions. Browsing and annotating leave the audio unchanged.
> Saving a selection writes audio. Check the destination before confirming
> replacement, including any matching `.sound.yaml` sidecar.

![The explorer with a recording of a night selected](soundexplorer/docs/images/explorer-overview.png)


## What is in soundexplorer

**A browser for recordings** (`sound-browser`)

- Oscillogram and spectrogram of recordings of any length, shown at once and
  refined while you look. No waiting for an overview to be computed, no extra
  files on disk.
- Zoom from a whole night down to single samples, in time and in frequency.
- Select a stretch of time and a band of frequencies; read off times,
  duration, frequencies, peak frequency and level.
- Listen to what you see. Play only the selected frequencies, so that a soft
  call is not drowned by noise above and below it. Slow playback down to hear
  ultrasound such as bats. Stereo from any two channels.
- Save a selection as a new file, with its time and description. The original
  recording is never touched.
- Annotate what you find: mark a selection with a label and a note. The
  annotations are kept in a JSON text file beside the recording, read as a
  table from Python, and can be exported as a selection table for Raven.
- Several channels one below the other, to the same scale, for microphone
  arrays and stereo pairs.
- Time of day on the axis when the recording knows when it started.

See [the browser guide](soundexplorer/docs/browser.md) and [keyboard shortcuts](soundexplorer/docs/shortcuts.md).

**An explorer for folders of recordings** (`sound-explorer`)

- A folder tree that lists only audio files, with duration, channels, sample
  rate and start time next to each.
- Click a file to see its spectrogram, everything that is known about it
  (including the metadata that recorders write into WAVE files), or its
  description.
- Select the files or folders of a recording that the recorder split up,
  right-click, and choose **New recording from selection** to describe them
  as one recording.

See [Browse a folder of recordings](soundexplorer/docs/explorer.md).

**An editor for descriptions of recordings** (`sound-editor`) and **an inspector** (`sound-inspector`)

A sidecar is a small, readable text file next to your audio files that says
which files together are one recording, and what the files themselves get
wrong or leave out: the true sample rate, when the recording started, what
each channel is. See [Describing a recording](soundexplorer/docs/editor.md) and
[Using the inspector](soundexplorer/docs/inspector.md).

## What is in soundlab

Try [a first analysis](soundlab/docs/analysis.md) with a synthetic call
or [measure annotated calls](soundlab/docs/annotations.md) in a recording.

To [find events](soundlab/docs/detection.md), use `snapped` to refine one interval or
`split_into` to find the individual events in it. The resulting annotations
record the search region, settings and background used for the calculation.

For measurements, extract an [episode](soundlab/docs/episodes.md) with optional
surrounding audio. Use `Analysis` to compute a [spectrogram, mean spectrum
or peak frequency contour](soundlab/docs/representations.md). The [feature functions](soundlab/docs/features.md)
also work directly on arrays, without a desktop environment.

With the `gui` extra, `soundlab` opens the explorer with an **annotation mode**: draw a rough box
around a sound and its start and stop are found in the sound; label it from
the keyboard; split a trill into its elements with one key; mark songs,
the syllables in them, and noise. Automatic annotations record the settings, background level
and search region used to estimate their boundaries. See [Annotate and review songs](soundlab/docs/lab.md).

Annotations made in the lab are shown in soundexplorer as they are, with
their levels and parts, and what soundexplorer changes leaves the rest in
place.

## Installing

Use Python 3.12 or newer. Choose one of the following installations from PyPI.

**Soundlab for Python** provides the analysis functions for notebooks,
scripts and batch jobs. It requires NumPy and [sound](https://github.com/gbeckers/sound)
and runs without Qt or Sound Explorer.

```sh
python -m pip install soundlab
```

**Sound Explorer** includes the recording browser, inspector and sidecar editor.

```sh
python -m pip install soundexplorer
```

**Soundlab with the desktop application** includes the Python library,
Sound Explorer and the interactive annotation tools. The `gui` extra
also installs Qt through Sound Explorer.

```sh
python -m pip install "soundlab[gui]"
```

## Getting started

Follow [From a memory card to a recording](soundexplorer/docs/first-recording.md)
to combine files, correct the recorder clock and mark a call.
[What happens to my files?](soundexplorer/docs/files.md) explains what to keep.

Open a folder of recordings:

```
sound-explorer /path/to/recordings
```

or a single recording:

```
sound-browser recording.wav
```

In the browser: scroll to zoom, drag to move, Shift + drag to select, Space to
play. The [browser guide](soundexplorer/docs/browser.md) has the rest.

## Documentation

Use [sound](https://github.com/gbeckers/sound/blob/main/docs/index.md)
to read recordings, arrange playback sequences or work with sidecars and
annotations in Python. Use [Sound Explorer](soundexplorer/docs/first-recording.md)
to inspect and label recordings. From the same annotation document you can
[measure individual calls with Soundlab](soundlab/docs/annotations.md) or
[import intervals into a Notelab study](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#importing-annotation-files-from-sound).

- [Sound Explorer manual](soundexplorer/docs/index.md) and [release notes](soundexplorer/docs/releases.md)
- [Soundlab manual](soundlab/docs/index.md) and [release notes](soundlab/docs/releases.md)

## Contributing and feedback

The [ecosystem design guide](docs/ecosystem-design.md) explains how the
four packages work together and where to add a feature.

Reports of files that do not open, of things that are unclear, and of what you
miss are welcome in the [issue tracker](https://github.com/gbeckers/soundexplorer/issues).

To work on the code:

```
git clone https://github.com/gbeckers/soundexplorer
cd soundexplorer
pip install -e "./soundexplorer[dev,docs]" -e "./soundlab[dev,docs]"
(cd soundexplorer && pytest)
(cd soundlab && pytest)
python -m sphinx -W -b html soundexplorer/docs soundexplorer/docs/_build/html
python -m sphinx -W -b html soundlab/docs soundlab/docs/_build/html
```

Installing both local packages together lets you test the desktop application
with your local changes. To work on the analysis functions
alone, run `pip install -e "./soundlab[dev]"` in a fresh environment
and run `(cd soundlab && pytest)`. The two GUI test modules will be skipped.

To work on `sound` at the same time, add `-e ../sound` to the installation command.

To build only the Soundlab manual without Qt, install `./soundlab[docs]`
in a fresh environment and run the second Sphinx command above.
To refresh Sound Explorer screenshots, run
`python soundexplorer/docs/screenshots.py /path/to/recordings`.

The Sound Explorer Read the Docs project uses `.readthedocs.yaml`.
Configure the Soundlab project to use `soundlab/.readthedocs.yaml`
in the same repository.

### Reproducing the CI tests

The [CI workflow](https://github.com/gbeckers/soundexplorer/blob/main/.github/workflows/ci.yml)
runs on pushes and pull requests to `main`. You can also start it from
**Actions → CI → Run workflow**. It tests Python 3.12, 3.13 and 3.14 on
Linux, macOS and Windows. A separate Linux job checks formatting, lint,
types and the documentation build.

To reproduce the test stages, start in the repository root with a fresh
virtual environment. Set `QT_QPA_PLATFORM` to `offscreen` in your shell
(`export QT_QPA_PLATFORM=offscreen` in Bash or
`$env:QT_QPA_PLATFORM = "offscreen"` in PowerShell).

```sh
python -m pip install "./soundlab[test]"
python -m pip check
python -I -X faulthandler .github/test_installed.py soundlab --headless

python -m pip install "./soundexplorer[test]"
python -m pip check
python -I -X faulthandler .github/test_installed.py soundexplorer
python -I -X faulthandler .github/test_installed.py soundlab
```

These commands build and install wheels from the same checkout. The test
runner checks where the packages were imported from and disables pytest's
local `src` path. The first run requires PySide6 and Sound Explorer to be
absent. The desktop runs require Qt Widgets and Qt Multimedia to load.
Playback tests that need an output device can skip on machines without one.
Each test process must exit successfully, including Qt shutdown.

## History

These programs were part of the [sound](https://github.com/gbeckers/sound) repository until its commit
`e297bae` (December 2026), as the packages `soundgui`, later `soundexplorer`
and `soundlab`. Their earlier history is there.

## Use of AI in development

`soundlab` and `soundexplorer` are developed by Gabriël Beckers with AI assistance, 
disclosed in commit messages when used. Code changes are requested by the human 
maintainer and committed only after review of the diffs, manual testing, and approval.
[AGENTS.md](AGENTS.md) defines the rules for AI assistance. The maintainer
retains responsibility for the code and scientific decisions.

## License

BSD 3-clause; see [LICENSE](LICENSE).
