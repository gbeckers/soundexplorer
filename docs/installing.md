# Installing

Use Python 3.12 or newer and Git. Choose one of these installations from GitHub.
Both packages require `sound>=0.3.0,<0.4`. Pip installs it automatically.

**Soundlab for Python** provides the analysis functions for notebooks,
scripts and batch jobs. It requires NumPy and [sound](https://github.com/gbeckers/sound)
and runs without Qt or Sound Explorer.

```sh
python -m pip install "soundlab @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundlab"
```

**Sound Explorer** includes the recording browser, inspector and sidecar editor.

```sh
python -m pip install "soundexplorer @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundexplorer"
```

**Soundlab with the desktop application** includes the Python library,
Sound Explorer and the interactive annotation tools. The `gui` extra
also installs Qt through Sound Explorer.

```sh
python -m pip install "soundlab[gui] @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundlab"
```

## The programs

| Command | What it opens | Package |
|---|---|---|
| `sound-explorer [FOLDER]` | A folder of recordings: a list of the audio files in it, and for the one selected its spectrogram, what is known about it, and its description; see [Using the explorer](explorer.md) | soundexplorer |
| `sound-browser [FILE]` | One recording as oscillogram and spectrogram; see [Using the sound browser](browser.md) | soundexplorer |
| `sound-inspector [FILE]` | Everything that is known about one file; see [Using the inspector](inspector.md) | soundexplorer |
| `sound-editor [FILE]` | The description (sidecar) of a recording; see [Describing a recording](editor.md) | soundexplorer |
| `soundlab [FOLDER or FILE]` | The explorer with tools for bioacoustics, in development: marking sounds whose edges are found in the sound; see [Using the sound lab](lab.md) | `soundlab[gui]` |

`python -m soundexplorer` and `python -m soundlab` do the same as
`sound-explorer` and `soundlab`.

## File formats

Uncompressed WAVE files are read directly, including the large variants
(RF64, BW64) and the metadata that field recorders embed. Other formats, such
as FLAC and MP3, are read through libsndfile. See
[How audio files are read](https://github.com/gbeckers/sound/blob/main/docs/reading-files.md) of the sound library.

## For development

```
git clone https://github.com/gbeckers/soundexplorer
cd soundexplorer
pip install -e "./soundexplorer[dev,docs]" -e "./soundlab[dev]"
(cd soundexplorer && pytest)
(cd soundlab && pytest)
sphinx-build -b html docs docs/_build/html
```

Installing both local packages together makes the GUI available without fetching
a second copy of Sound Explorer from GitHub. To work on the analysis functions
alone, run `pip install -e "./soundlab[dev]"` in a fresh environment
and run `(cd soundlab && pytest)`. The two GUI test modules will be skipped.

Run `docs/screenshots.py` to refresh the documentation images after changing
the appearance of the programs.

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
