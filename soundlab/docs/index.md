# Soundlab

Soundlab provides Python tools for finding and measuring acoustic events.
Use them in scripts and notebooks without Qt. The optional desktop
application adds song and syllable review to Sound Explorer.

## Getting started

[Install Soundlab](installing.md) and choose a starting point.

- Extract an [episode](episodes.md) from a recording or an annotation.
  Use `Analysis` to reuse samples and computed results.
- Compute [spectrograms, mean spectra and peak frequency contours](representations.md).
  The examples start with a synthetic tone.
- [Measure spectra and contours](features.md) using NumPy arrays.
- [Find events in Python](lab.md#in-python) and keep a record of
  [how their boundaries were chosen](boundaries.md).
- [Review a song](lab.md#reviewing-a-song) in the desktop application.

See the [Python API](api.md) and [release notes](releases.md).

:::{note}
Soundlab is in alpha. Algorithms, settings and file formats may change.
Record the package versions and analysis settings when reporting results.
:::

```{toctree}
:caption: Using Soundlab in Python
:maxdepth: 2

installing
episodes
representations
features
```

```{toctree}
:caption: Optional desktop application
:maxdepth: 2

lab
```

```{toctree}
:caption: Reference
:maxdepth: 2

api
boundaries
releases
```
