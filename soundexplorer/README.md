# Sound Explorer

[![PyPI version](https://img.shields.io/pypi/v/soundexplorer.svg)](https://pypi.org/project/soundexplorer/)
[![Supported Python versions](https://img.shields.io/pypi/pyversions/soundexplorer.svg)](https://pypi.org/project/soundexplorer/)
[![GitHub CI status](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml/badge.svg)](https://github.com/gbeckers/soundexplorer/actions/workflows/ci.yml)
[![Documentation status](https://app.readthedocs.org/projects/soundexplorer/badge/?version=latest)](https://soundexplorer.readthedocs.io/en/latest/)
[![License: BSD 3-Clause](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](https://github.com/gbeckers/soundexplorer/blob/main/LICENSE)

Browse folders of recordings, inspect spectrograms and oscillograms, and
listen to individual calls or a whole night of sound. You can measure times,
frequencies and levels, annotate events and describe a recording that spans
several files. Browsing and annotating leave the audio unchanged.

When saving a selection as WAVE, check both filenames in the confirmation
dialog. Replacing an export can also replace or remove its `.sound.yaml`
sidecar. Choose a new name to keep the previous export and its metadata.

> **Status: alpha.** `soundexplorer` is in daily use by the author, but API names,
> file formats, and behavior can still change between versions.

## Getting started

Use Python 3.12 or newer. Install Sound Explorer and start the explorer.

```sh
python -m pip install soundexplorer
sound-explorer
```

Choose **File ▸ Open folder…**, select a recording and click in the picture.
Scroll to zoom, drag to move, Shift + drag to select and press Space to play.
Follow [From a memory card to a recording](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/first-recording.md)
to organize a folder of recordings and mark a call.
See the [browser guide](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/browser.md) for more.

## Programs

- `sound-explorer [FOLDER]` browses recordings and their metadata.
- `sound-browser [FILE]` opens a recording for listening, measurement and annotation.
- `sound-inspector [FILE]` shows the information stored in an audio file.
- `sound-editor [FILE]` edits the recording description in a sidecar file.

Sound Explorer uses the [sound](https://github.com/gbeckers/sound) library
(`>=0.3.1,<0.4`), installed automatically by pip.
See the [installation guide](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/installing.md)
for the other launch commands and supported formats.

BSD 3-clause license. See LICENSE.
