# How the browser draws a recording

Open [Settings](settings.md) (Ctrl+,) and find **Spectrogram ▸ Overview** to change how the
browser scans a recording. Both modes use the same grid of spectral
windows. **Progressive**, the default, samples that grid for long views.
It draws a coarse picture first and refines it while you leave the view
in place. Zoom in until each pixel spans at most 64 window centres and
Progressive automatically scans the complete grid. **Complete** always
does this, working from left to right.

The status line describes what the browser is actually computing.

- **Sampled scan · up to 32 windows per pixel** means the browser inspects
  a sample of the audio. The oscillogram also shows only sampled portions.
  Short sounds can be missed. Zoom in or switch to Complete to check.
- **Complete overview** uses every valid window on a grid anchored to the
  start of the Sound. The status line gives the spacing between centres
  (the hop) in frames. The oscillogram includes every defined sample.
  A short stretch of audio between gaps can fall entirely between centres.
  The status line counts such stretches in the view.
- **Processing 40%** refers to the work planned for this view. **Finished**
  means the final picture is on screen. A finished sampled scan can still
  miss sounds.

Embedded browsers can also show **Cached overview** or **Cached sampled
scan**. These views use summaries previously prepared by the host
application. A brief event can appear in a neighbouring column because
the stored and displayed columns have different boundaries.

The spectrogram reserves three colours outside its level scale. With
**Pointer guides** enabled, the label explains why a level is unavailable.

| Guide | What the column shows |
| --- | --- |
| **gap** | No recorded audio anywhere in the column. The gap colour depends on the colormap. |
| **not inspected** | Blue-grey. The scan has yet to visit this column. |
| **no window** | Teal. The column contains audio but has no spectrum to display. |

At close zoom, the browser draws each spectrum up to half a hop on
either side of its centre, stopping at gaps. The guide reports the level
of that spectrum anywhere in the coloured cell. The nearest centre to
the pixel midpoint supplies the reading. An exact tie goes to the later
centre. Moving within a cell does not produce a new measurement.

A view containing no centre shows no spectrum. Zoom out or choose a
shorter window to see more centres.

The oscillogram breaks where no waveform data are available. Intentional
silence in a playback sequence has defined samples and is drawn as audio.
With automatic levels, zero power uses the lowest colour even in an entirely
silent view.

A gap shorter than a pixel can share a column with recorded audio. The
column shows the available data, but the guide says **gap** inside the
missing interval. While the previous view is still on screen after a zoom
or pan, **updating** replaces the level.

See [display settings](settings.md) to adjust the window, colours and
pointer guides. [Selection measurements](selection.md#details-of-the-selection)
have their own calculation.
