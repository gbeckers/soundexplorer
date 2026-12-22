# Sound Explorer

Browse folders of recordings, inspect spectrograms and oscillograms,
listen to calls and mark what you find.

A recorder may split a night of audio across several files. Describe them
in a [sidecar](editor.md) to browse them as one recording. You can zoom
from the whole night to a single call without converting the audio first.

![The explorer with a night of recording selected](images/explorer-overview.png)

## Getting started

[Install Sound Explorer](installing.md), then open a folder of recordings.

```sh
sound-explorer /path/to/recordings
```

Select a file in the [explorer](explorer.md). In the [browser](browser.md),
scroll to zoom, drag to move, Shift + drag to select and press Space to play.
Use the [Info tab](inspector.md) to inspect file metadata and the
[Sidecar tab](editor.md) to describe the recording or correct its start time.

Developers can [embed the browser](embedding.md) in a PySide6 application.
See the [Python API](api.md) and [release notes](releases.md).

:::{note}
Sound Explorer is in alpha. Names, file formats and behaviour may change.
Browsing and annotating leave the audio unchanged. When saving a selection,
check the destination audio and sidecar before confirming replacement.
:::

```{toctree}
:caption: Using Sound Explorer
:maxdepth: 2

installing
explorer
browser
editor
inspector
```

```{toctree}
:caption: For developers
:maxdepth: 2

embedding
api
```

```{toctree}
:maxdepth: 1

releases
```
