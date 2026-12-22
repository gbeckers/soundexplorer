# Installing Sound Explorer

Use Python 3.12 or newer. From a terminal, install Sound Explorer and
open a folder of recordings.

```sh
python -m pip install soundexplorer
sound-explorer /path/to/recordings
```

Pip installs Qt and `sound>=0.3.1,<0.4` automatically. You can also run
`python -m soundexplorer` to open the explorer.

## The programs

| Command | What it opens |
|---|---|
| `sound-explorer [FOLDER]` | A folder of recordings: a list of the audio files in it, and for the one selected its spectrogram, what is known about it, and its description; see [Using the explorer](explorer.md) |
| `sound-browser [FILE]` | One recording as oscillogram and spectrogram; see [Using the sound browser](browser.md) |
| `sound-inspector [FILE]` | Everything that is known about one file; see [Using the inspector](inspector.md) |
| `sound-editor [FILE]` | The description (sidecar) of a recording; see [Describing a recording](editor.md) |

## File formats

Uncompressed WAVE files are read directly, including the large variants
(RF64, BW64) and the metadata that field recorders embed. Other formats, such
as FLAC and MP3, are read through libsndfile. See
[How audio files are read](https://github.com/gbeckers/sound/blob/main/docs/reading-files.md) of the sound library.
