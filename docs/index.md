# soundexplorer and soundlab

**Sound Explorer** lets you browse, listen to and annotate long recordings.
**Soundlab** provides Python tools for finding and measuring sounds.
Its optional desktop application adds song and syllable review to Sound
Explorer.

A recorder may split a night of audio across several files. Describe them
in a [sidecar](editor.md) to browse them as one recording. You can zoom
from the whole night to a single call without converting the audio first.

![The browser showing an hour of a recording](images/browser-overview.png)

:::{note}
Both packages are in alpha. Names, file formats and behaviour may change.
Browsing and annotating leave the audio unchanged. When saving a selection,
check the destination audio and sidecar before confirming replacement.
:::

## Getting started

Choose an [installation](installing.md) or see the [release notes](releases.md).

- **Explore recordings.** [Browse a folder](explorer.md), [listen to and
  annotate a recording](browser.md) or [inspect file metadata](inspector.md).
- **Review songs.** [Use the Soundlab desktop tools](lab.md) to mark songs,
  check proposed syllable boundaries or label intervals manually.
- **Analyse audio in Python.** [Find events](lab.md#in-python), extract
  [episodes](episodes.md), compute [spectrograms and peak frequencies](representations.md)
  and [measure spectra and contours](features.md). These tools work without Qt.
- **Build an application.** [Embed the browser](embedding.md) or consult
  the [Python reference](api.md).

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
episodes
representations
features
boundaries
```

```{toctree}
:caption: Reference
:maxdepth: 2

embedding
api
releases
```

```{toctree}
:caption: Design proposals
:maxdepth: 1

vocalization-workflow
annotation-proposal
```
