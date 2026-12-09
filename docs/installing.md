# Installing

Python 3.12 or newer is needed. The packages are not on PyPI yet; install
them from GitHub. For the explorer, the browser, the inspector and the
editor:

```
pip install "soundexplorer @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundexplorer"
```

For the sound lab as well:

```
pip install "soundlab @ git+https://github.com/gbeckers/soundexplorer#subdirectory=soundlab"
```

Both install the [sound](https://github.com/gbeckers/sound) library with them, with support for
sidecars and for file formats other than WAVE, and Qt (PySide6) for the
windows.

## The programs

| Command | What it opens | Package |
|---|---|---|
| `sound-explorer [FOLDER]` | A folder of recordings: a list of the audio files in it, and for the one selected its spectrogram, what is known about it, and its description; see [Using the explorer](explorer.md) | soundexplorer |
| `sound-browser [FILE]` | One recording as oscillogram and spectrogram; see [Using the sound browser](browser.md) | soundexplorer |
| `sound-inspector [FILE]` | Everything that is known about one file; see [Using the inspector](inspector.md) | soundexplorer |
| `sound-editor [FILE]` | The description (sidecar) of a recording; see [Describing a recording](editor.md) | soundexplorer |
| `soundlab [FOLDER or FILE]` | The explorer with tools for bioacoustics, in development: marking sounds whose edges are found in the sound; see [Using the sound lab](lab.md) | soundlab |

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

The tests of each package are run from its own folder. The pictures in the
documentation are made by `docs/screenshots.py`; run it again after a change
to how the programs look.
