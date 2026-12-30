# Release notes

See [Installing](installing.md) for setup instructions.

## Unreleased

- Optionally filter [pulse candidates](pulses.md#distinguish-broadband-pulses-from-beating-tones) by spectral flatness and inspect each decision.

- Inspect [amplitude envelopes and pulses](pulses.md) in Python. The new
  `pulses` extra includes SciPy. Recorded margins are optional.

- The [annotation controls](lab.md) can fold in Sound Explorer versions
  that support collapsible settings. Assisted review opens them automatically.

## Soundlab 0.2.0

For scripts and notebooks, install `soundlab`. If you use the desktop
application, install `soundlab[gui]` to include Sound Explorer and Qt.

- Use the [named axes](representations.md#named-axes) on `Spectrogram`,
  `Spectrum` and `Contour`. Notelab now uses the same spectrogram order.
  Remove any swap of time and frequency when comparing current arrays.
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
