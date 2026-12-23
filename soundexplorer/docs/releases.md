# Release notes

See [Installing](installing.md) for setup instructions.

## Unreleased

- Fold individual [settings sections](settings.md) to make room in short
  windows. The browser remembers which sections you leave open.

- [Inspect individual samples](browser.md#inspecting-individual-samples)
  with a highlighted dot and a time guide across waveforms and spectrograms.
  At close zoom the browser displays sample time and view duration on
  separate lines. Frame zero stays at the left boundary with its full dot visible.
- **File ▸ Open reference sound** generates a [stereo example](reference-sound.md)
  with known times, frequencies and amplitudes. Show optional markers or
  export the entire example as a WAVE file.
- Corrected a frequency offset in the spectrogram image. Each FFT bin
  now appears at its centre frequency. The pointer and automatic colour
  range use the same bin spacing, including for odd FFT lengths.
  The change leaves the underlying spectra and selection measurements unchanged.
- The [spectrogram window](settings.md#spectrogram) now follows the
  requested duration across recordings. Choose a preset or enter a
  duration in milliseconds. Previous frame counts have no stored sample
  rate, so the first session after upgrading starts at 10 ms.
- Embedded browsers can use [`panel.set_window_ms()`](embedding.md#spectrogram-window).
  Overview requests still specify the window in frames.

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
