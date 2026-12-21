# Sound Explorer

Browse folders of recordings, inspect spectrograms and oscillograms, and
listen to individual calls or a whole night of sound. You can measure times,
frequencies and levels, annotate events and describe a recording that spans
several files. Your original audio files stay unchanged.

## Getting started

Use Python 3.12 or newer. Install Sound Explorer and open a recording.

```sh
python -m pip install soundexplorer
sound-browser recording.wav
```

Scroll to zoom, drag to move, Shift + drag to select and press Space to play.
See the [browser guide](https://github.com/gbeckers/soundexplorer/blob/main/docs/browser.md) for more.

## Programs

- `sound-explorer [FOLDER]` browses recordings and their metadata.
- `sound-browser [FILE]` opens a recording for listening, measurement and annotation.
- `sound-inspector [FILE]` shows the information stored in an audio file.
- `sound-editor [FILE]` edits the recording description in a sidecar file.

Sound Explorer uses the [sound](https://github.com/gbeckers/sound) library.
See the [installation guide](https://github.com/gbeckers/soundexplorer/blob/main/docs/installing.md)
for development instructions and the optional Soundlab analysis tools.

BSD 3-clause license. See LICENSE.
