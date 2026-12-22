# Release notes

This release is in preparation. See [Installing](installing.md).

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
