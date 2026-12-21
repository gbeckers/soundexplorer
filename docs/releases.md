# Release notes

These releases are in preparation. The two packages have independent
versions. See [Installing](installing.md) for the three installation options.

## Sound Explorer 0.1.0

This first release provides four desktop programs for working with long
recordings. Start with `sound-explorer` to browse a folder or `sound-browser`
to open one recording. Use `sound-inspector` to examine file metadata and
`sound-editor` to describe a recording that spans several files.

- [Browse and listen](browser.md) to selected time intervals, frequency
  bands and channels. Saving a selection writes the selected time across
  **all channels and frequencies**, even when playback is filtered.
- Keep annotations beside the recording and export intervals to Raven.
  A table is a snapshot. Export again after changing the annotations.
- [Embed the browser](embedding.md) in a PySide6 application and provide
  your own annotations or display overviews.

Sound Explorer requires `sound>=0.3.1,<0.4`. When replacing a WAVE export,
check the matching sidecar too. The writer may replace or remove it.
Raven tables require a `.txt` extension. Applications using
`BrowserPanel.save_selection` or `BrowserPanel.export_raven` must explicitly
pass `overwrite=True` to replace an existing destination.

## Soundlab 0.2.0

For scripts and notebooks, install `soundlab`. If you use the desktop
application, install `soundlab[gui]` to include Sound Explorer and Qt.

- Refine a rough selection with `snap` or split a sequence with `split`.
  Use `snapped` or `split_into` to keep [boundary provenance](boundaries.md)
  with the resulting annotations.
- Extract an [episode](episodes.md) with optional margins and retain its
  original frame coordinates. Materialize the excerpt before closing the
  source if you need to use the samples later.
- Compute [spectrograms, mean spectra and peak frequency contours](representations.md).
  Use the [feature functions](features.md) to measure spectra and summarize
  contours in Python.
- In the desktop application, [review a song](lab.md#reviewing-a-song)
  manually or with suggested syllable boundaries. Check the saved intervals
  before marking the song reviewed.

The Python library accepts `sound>=0.3.0,<0.4`. The desktop extra inherits
Sound Explorer's higher minimum. Both packages are in alpha. Record the
package versions and analysis settings when reporting results.
