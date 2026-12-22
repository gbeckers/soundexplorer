# Install and open Sound Explorer

You need Python 3.12 or newer on the computer where you want the windows
to open. One installation includes the folder explorer, audio browser,
file inspector and sidecar editor.

## Install

Open a terminal (PowerShell on Windows). Run the commands one at a time.
The first prints the Python version. Check it before continuing.

```sh
python --version
python -m pip install soundexplorer
```

If your computer uses `python3` or `py` to start Python, use that command
in place of `python` throughout. Pip installs Qt and `sound>=0.3.1,<0.4`
automatically.

## Open your first folder

In the same terminal run

```sh
sound-explorer
```

Choose **File ▸ Open folder…** or drag a folder onto the window. If the
terminal cannot find `sound-explorer`, use `python -m soundexplorer`
with the same Python you used to install it.

Select a recording and click inside the picture. Press Space to play or
pause. Follow [From a memory card to a recording](first-recording.md)
to organize several files and mark a call.

## Open a particular tool

You can start any tool on its own. Replace the example names with your
own paths. Put quotes around paths containing spaces.

| Command | What it opens |
|---|---|
| `sound-explorer "Field recordings"` | [A folder](explorer.md) with Browser, Info and Sidecar tabs |
| `sound-browser night.wav` | [One recording](browser.md) for listening, measurement and annotation |
| `sound-inspector night.wav` | [Information stored in the file](inspector.md) |
| `sound-editor night.sound.yaml` | [The recording description](editor.md) |

## File formats

Uncompressed WAVE files are read directly, including RF64 and BW64 files
and embedded recorder metadata. Other formats such as FLAC and MP3 depend
on the installed libsndfile support. See [How audio files are read](https://github.com/gbeckers/sound/blob/main/docs/reading-files.md).
[Saving an excerpt](export.md) writes a WAVE file.
