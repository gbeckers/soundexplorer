# Sound Explorer

Open a folder of recordings, listen to a call and mark where you heard it.
If your recorder split a night across several files, you can browse them
as one recording and correct the start time without rewriting the audio.

[Install Sound Explorer](installing.md) and follow
[From a memory card to a recording](first-recording.md).
You can use your own files. No programming is needed.

![Six audio files listed beside the selected sidecar showing a night of rainforest sound](images/explorer-overview.png)

## What would you like to do?

| Task | Where to start |
|---|---|
| Find a recording by date or duration | [Browse a folder](explorer.md) and [inspect the file information](inspector.md) |
| Hear a call or slow down ultrasound | [Listen and zoom](browser.md) or [choose a channel](channels.md) |
| Check a time, frequency or level | [Select and measure a sound](selection.md) |
| Try the browser without a recording | [Check the reference sound](reference-sound.md) |
| Correct a recorder clock or name microphones | [Describe the recording in a sidecar](editor.md) |
| Return to a call later | [Mark an interval or a point](annotations.md) |
| Share a sound or send labels to Raven | [Save an excerpt](export.md) or [export a selection table](annotations.md#exporting-intervals) |

A **sidecar** is a small text file beside the audio. It tells Sound
Explorer which files belong together and what you know about them.
[What happens to my files?](files.md) explains what to keep together
when you move or share a recording.

Sound Explorer is in alpha. Names, file formats and behaviour may change.
See the [release notes](releases.md), [shortcuts](shortcuts.md) and
[display and playback settings](settings.md).

For developers, see [opening a recording from Python](python.md),
[embedding the browser](embedding.md) and the [Python API](api.md).

```{toctree}
:caption: Getting started
:maxdepth: 1

installing
first-recording
reference-sound
files
```

```{toctree}
:caption: Organize recordings
:maxdepth: 2

explorer
inspector
editor
```

```{toctree}
:caption: Browse and listen
:maxdepth: 2

browser
selection
channels
annotations
export
```

```{toctree}
:caption: Reference
:maxdepth: 2

shortcuts
settings
overview
releases
```

```{toctree}
:caption: For developers
:maxdepth: 1

python
embedding
api
```
