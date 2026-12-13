# soundexplorer and soundlab

Programs for scientists and nature recordists who work with audio recordings:
look at them, listen to them, describe them and mark what you find, however
long they are.

A night in the forest is easily ten hours and ten gigabytes, often cut into
several files by the recorder. These programs treat such a recording as one
thing. Only the part you look at is read, so a recording of a night opens as
quickly as one of a second, and nothing is converted, copied or cached on the
way.

![The browser showing an hour of a recording](images/browser-overview.png)

:::{note}
The programs are in an early stage. They are in daily use by the author, but
names, file formats and behaviour can still change between versions. Audio
files are never modified: everything that is written goes into small text
files next to them.
:::

## Where to go

- New here: [Installing](installing.md), then
  [Using the explorer](explorer.md) for a folder of recordings, or
  [Using the sound browser](browser.md) for one recording.
- Recordings of several files, wrong clocks, names of channels:
  [Describing a recording](editor.md).
- What is in a file: [Using the inspector](inspector.md).
- Marking many sounds exactly, for bioacoustics:
  [Using the sound lab](lab.md).
- Analysing recordings in Python: the [sound](https://github.com/gbeckers/sound) library, on which
  these programs are built.

```{toctree}
:caption: soundexplorer
:maxdepth: 2

installing
explorer
browser
editor
inspector
```

```{toctree}
:caption: soundlab
:maxdepth: 2

lab
boundaries
```

```{toctree}
:caption: Reference
:maxdepth: 2

api
annotation-proposal
```
