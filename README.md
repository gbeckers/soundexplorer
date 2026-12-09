# soundexplorer and soundlab

Programs for scientists and nature recordists who work with audio recordings, built on the 
[sound](https://github.com/gbeckers/sound) library. This repository holds two Python packages:

- **soundexplorer**: browse folders of recordings, look at spectrograms and oscillograms of recordings of any length, 
  listen, measure times, frequencies and levels, describe recordings with sidecars, and mark what you find. It is meant 
  to stay small: efficient viewing of large collections of large recordings, without many analysis functions.
- **soundlab**: the same programs with tools for bioacoustics added. At present that is an annotation mode for marking 
  many sounds quickly and exactly, in which the edges of each sound are found in the sound itself. It is in 
  development and will grow methods and settings for particular groups of animals.

> **Status: alpha.** The programs are in daily use by the author, but names, file formats and behavior can still 
> change between versions; soundlab most of all. Audio files are never modified: everything that is written goes into 
> small text files next to them.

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

`soundlab` opens the explorer with an **annotation mode**: draw a rough box
around a sound and its start and stop are found in the sound; label it from
the keyboard; split a trill into its elements with one key; mark songs,
the syllables in them, and noise. Each annotation keeps the settings, the
background level and the rough box its edges were found with, so that they
can be found again exactly. See [Using the sound lab](docs/lab.md).

Annotations made in the lab are shown in soundexplorer as they are, with
their levels and parts, and what soundexplorer changes leaves the rest in
place.

## Installing

Python 3.12 or newer is needed. The packages are not on PyPI yet; install
them from GitHub:

```
pip install "soundexplorer @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundexplorer"
```

and, for the lab as well:

```
pip install "soundlab @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundlab"
```

Both install the [sound](https://github.com/gbeckers/sound) library with them.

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

The tests of each package are run from its own folder. To work on `sound` at
the same time, install your clone of it first (`pip install -e
"../sound[all]"`) and add `--no-deps` to the line above.

## History

These programs were part of the [sound](https://github.com/gbeckers/sound) repository until its commit
`e297bae` (December 2026), as the packages `soundgui`, later `soundexplorer`
and `soundlab`. Their earlier history is there.

## License

BSD 3-clause; see [LICENSE](LICENSE).
