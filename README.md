# soundexplorer and soundlab

Programs for scientists and nature recordists who work with audio recordings, built on the 
[sound](https://github.com/gbeckers/sound) library. This repository holds two Python packages:

- **soundexplorer**: browse folders of recordings, look at spectrograms and oscillograms of recordings of any length, 
  listen, measure times, frequencies and levels, describe recordings with sidecars, and mark what you find. It is meant 
  to stay small: efficient viewing of large collections of large recordings, without many analysis functions.
- **soundlab** is a Python library for bioacoustic analysis. Refine the
  boundaries of a call or split a trill into syllables in a script or notebook.
  The optional desktop application adds these tools to Sound Explorer.

> **Status: alpha.** The programs are in daily use by the author, but names, file formats and behavior can still 
> change between versions. Browsing and annotating leave the audio unchanged.
> Saving a selection writes audio. Check the destination before confirming
> replacement, including any matching `.sound.yaml` sidecar.

![The explorer with a recording of a night selected](docs/images/explorer-overview.png)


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

See [Using the sound browser](docs/browser.md) for all of it.

**An explorer for folders of recordings** (`sound-explorer`)

- A folder tree that lists only audio files, with duration, channels, sample
  rate and start time next to each.
- Click a file to see its spectrogram, everything that is known about it
  (including the metadata that recorders write into WAVE files), or its
  description.
- Select the files or folders of a recording that the recorder split up,
  right-click, and choose **New recording from selection** to describe them
  as one recording.

See [Using the explorer](docs/explorer.md).

**An editor for descriptions of recordings** (`sound-editor`) and **an inspector** (`sound-inspector`)

A sidecar is a small, readable text file next to your audio files that says
which files together are one recording, and what the files themselves get
wrong or leave out: the true sample rate, when the recording started, what
each channel is. See [Describing a recording](docs/editor.md) and
[Using the inspector](docs/inspector.md).

## What is in soundlab

In [Python](docs/lab.md#in-python), use `snapped` to refine one interval or
`split_into` to find the individual events in it. The resulting annotations
record the search region, settings and background used for the calculation.

For measurements, extract an [episode](docs/episodes.md) with optional
surrounding audio. Use `Analysis` to compute a [spectrogram, mean spectrum
or peak frequency contour](docs/representations.md). The [feature functions](docs/features.md)
also work directly on arrays, without a desktop environment.

With the `gui` extra, `soundlab` opens the explorer with an **annotation mode**: draw a rough box
around a sound and its start and stop are found in the sound; label it from
the keyboard; split a trill into its elements with one key; mark songs,
the syllables in them, and noise. Automatic annotations record the settings, background level
and search region used to estimate their boundaries. See [Using the sound lab](docs/lab.md).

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

Open a folder of recordings:

```
sound-explorer /path/to/recordings
```

or a single recording:

```
sound-browser recording.wav
```

In the browser: scroll to zoom, drag to move, Shift + drag to select, Space to
play. The [browser guide](docs/browser.md) has the rest.

## Documentation

- [Installing](docs/installing.md)
- [Using the explorer](docs/explorer.md)
- [Using the sound browser](docs/browser.md)
- [Describing a recording](docs/editor.md)
- [Using the inspector](docs/inspector.md)
- [Using the sound lab](docs/lab.md)
- [Analysis episodes](docs/episodes.md), [spectrograms](docs/representations.md) and [features](docs/features.md)
- [Embedding the browser](docs/embedding.md)
- [Release notes](docs/releases.md)

Reading recordings in your own Python programs is what the
[sound](https://github.com/gbeckers/sound) library is for.

## Contributing and feedback

Reports of files that do not open, of things that are unclear, and of what you
miss are welcome in the [issue tracker](https://github.com/gbeckers/soundexplorer/issues).

To work on the code:

```
git clone https://github.com/gbeckers/soundexplorer
cd soundexplorer
pip install -e "./soundexplorer[dev,docs]" -e "./soundlab[dev]"
(cd soundexplorer && pytest)
(cd soundlab && pytest)
sphinx-build -b html docs docs/_build/html    # the documentation
```

Installing both local packages together lets you test the desktop application
with your local changes. To work on the analysis functions
alone, run `pip install -e "./soundlab[dev]"` in a fresh environment
and run `(cd soundlab && pytest)`. The two GUI test modules will be skipped.

To work on `sound` at the same time, add `-e ../sound` to the installation command.

## History

These programs were part of the [sound](https://github.com/gbeckers/sound) repository until its commit
`e297bae` (December 2026), as the packages `soundgui`, later `soundexplorer`
and `soundlab`. Their earlier history is there.

## Use of AI in development

`soundlab` and `soundexplorer` are developed by Gabriël Beckers with AI assistance, 
disclosed in commit messages when used. Code changes are requested by the human 
maintainer and committed only after review of the diffs, manual testing, and approval.
[AGENTS.md](https://github.com/gbeckers/sound/blob/main/AGENTS.md) defines the rules for AI assistance. The maintainer
retains responsibility for the code and scientific decisions.

## License

BSD 3-clause; see [LICENSE](LICENSE).
