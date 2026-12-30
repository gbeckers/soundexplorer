# Look at and listen to a recording

Select a recording on the left of the [explorer](explorer.md) and open **Browser**.
You can also open a single recording with `sound-browser` and choose
**File ▸ Open…** or drop a file on the window. Open the audio file for
the original recording or its [sidecar](editor.md) for your corrections.

Choose **File ▸ Open reference sound** to [check the display](reference-sound.md)
using tones and impulses at known frequencies and times.

Click in the picture to give it keyboard focus. Point at a sound and
scroll up to zoom in. Drag left or right to move through time. Press
Space to play or pause and Home to return to the whole recording.

[Select and measure a sound](selection.md) · [Mark a call](annotations.md) ·
[Save an excerpt](export.md) · [Compare channels](channels.md) ·
[Settings](settings.md) · [Shortcuts](shortcuts.md)

## What you see

![The browser showing an hour of a recording](images/browser-overview.png)

*A recording of an hour from the Costa Rican rainforest. The status line says
that this picture is a sample of the sound.*

From top to bottom:

- **The toolbar**: Play and Stop, the **Channel** button, and on the right the
  **Settings** button.
- **The oscillogram**: a narrow strip with the waveform. The number to its
  left is the level of the largest sample in view, in decibels relative to
  full scale. For a [calibrated channel](settings.md#calibrated-channels) it is the
  largest sample in its unit, such as `0.98 Pa`.
- **The spectrogram**: time runs from left to right, frequency from bottom
  (0) to top (half the sample rate), in kHz. The bar in the top-left corner
  shows how long a round stretch of time is at the current zoom.
- **The time axis**: time of day if the recording knows when it started,
  otherwise time since its beginning.
- **Details of the selection**: two or more lines that appear when something
  is selected (see [Selecting](selection.md)).
- **The status line**: where the pointer is (time and frequency), how much
  time is in view, and how the picture was made. It also says how much is
  selected if that is not written at the selection itself (see
  [Times and frequencies at the selection](selection.md#times-and-frequencies-at-the-selection)).

:::{important}
A **sampled scan** can miss brief calls even when the status reads
**Finished**. Zoom in or choose **Settings ▸ Spectrogram ▸ Overview ▸ Complete**
to check. See [how the picture is made](overview.md) for gaps, colours and
the meaning of the status line.
:::

## Playing

| To | Do this |
|---|---|
| Play, pause, go on | Space, or the Play button |
| Stop | The Stop button |

- **What is played**: the selection if there is one. Otherwise playing starts
  at the left of the view and goes on to the end of the recording, or until
  you stop it.
- **Which frequencies**: if the selection has a band of frequencies, only that
  band is played, so that a soft sound is not drowned by what is above and
  below it. Turn off **Selected band only** in the settings to hear
  everything.
- **Which channel**: one channel is played, or two in stereo. With one
  channel shown it is that one; with several, see [Channels](channels.md).
- A line moves through the picture at the place that is heard. When it
  reaches the right side, the view moves on to what comes next, like turning a
  page, so that you can keep watching while you listen at any zoom. If you
  move the view away from the line yourself, it stays where you put it; bring
  the line back into view and it is followed again.

To hear sounds that are too high for the ear, such as bats, set **Speed** in
the settings to a fraction. Slower is also lower: at 1/8 everything is three
octaves down. A new speed counts from the next time that playing starts.
**Gain** makes soft recordings louder.

To hear a short passage, [select it](selection.md) before pressing Space.
Saving that passage includes all channels and frequencies, even when
playback is filtered.

## Moving and zooming

Use the mouse or the arrow keys in either window. The **View** menu
and its shortcuts, such as Ctrl+E, belong to the standalone browser.
See [keyboard shortcuts](shortcuts.md) for the differences.

Scrolling and dragging in the picture zoom and move in time only. The
frequencies have gestures of their own; see
[Zooming in frequency](#zooming-in-frequency).

| To | Do this |
|---|---|
| Zoom in or out at the pointer | Scroll up or down |
| Move earlier or later | Drag with the left button, or scroll sideways, or Shift + scroll |
| Move by a fifth of the view | Left and Right arrow keys |
| Zoom in or out at the centre | Up and Down arrow keys, or `+` and `-`, or **View ▸ Zoom in / Zoom out** |
| Show the whole recording | Home, or **View ▸ Whole recording** (Ctrl+0) |
| Zoom to what is selected | Enter, or **View ▸ Zoom to selection** (Ctrl+E) |

Zooming with the scroll wheel keeps the moment under the pointer where it is,
so point at what you want to see and scroll. At maximum zoom, consecutive
samples are 20 pixels apart. A 1,200-pixel plot then spans 60 frames,
or 1.25 ms at 48 kHz.

### Inspecting individual samples

Watch the oscillogram as you zoom in. At two frames per pixel or closer,
the browser reads the visible samples directly and draws a line through
them. When the spacing exceeds four pixels, dots mark the samples.
The connecting lines are a visual aid. Recording gaps break the trace.
Both overview modes show the same samples, even when the view contains
no spectral centre.

Move the pointer over the oscillogram to inspect the nearest visible
sample in that channel. When the dots are visible, the selected sample
stands out in orange. Enable **Settings ▸ Pointer guides** to follow its
time through every channel. In a recording gap the readout says **gap**
and the guide stays at the pointer.

The first status line gives the sample time, zero-based frame number and
signed amplitude relative to full scale (FS). Time is rounded to microseconds.
Use the frame number for an exact position. The second line gives the
duration of the entire view. For example, at maximum zoom an 840-pixel
plot covers 42 frames, or 0.875 ms at 48 kHz. The first sample of the
[reference sound](reference-sound.md#sample-times-in-praat) is at 0 s.

If the channel has a calibration scale and unit, the status line also
shows the amplitude in that unit. For example, a sample of 0.25 FS with
a scale of −2 Pa per full scale reads −0.5 Pa. This is the instantaneous
amplitude. The label at the left of the oscillogram gives the magnitude
used for the vertical scale.

The arrow keys, Home, Enter and Escape act on the picture when it has the
keyboard focus; click in it once if they do not respond.

### Zooming in frequency

At first the frequency axis shows everything from 0 to half the sample rate.
To look at a part of it:

| To | Do this |
|---|---|
| Zoom in or out at the pointer | Ctrl + scroll in a spectrogram, or scroll on the frequency axis (the numbers at the left) |
| Move to higher or lower frequencies | Drag the frequency axis up or down, or Page Up and Page Down |
| Zoom in or out at the centre | Ctrl + Up and Ctrl + Down |
| Zoom to the selected time and frequencies | Shift + Enter, or **View ▸ Zoom to selection, also in frequency** (Ctrl+Shift+E) |
| Show all frequencies again | Double-click the frequency axis, or **View ▸ All frequencies** (Ctrl+Shift+0) |

- The frequencies stay as you set them while you zoom and move in time, and
  also when you open another recording, so that you can look at the same band
  in one recording after another.
- All channels show the same frequencies.
- When each frequency bin occupies at least one screen pixel, the browser
  shows distinct bins. Zoom out until several bins share a pixel and the
  browser smooths the colours. This affects only the display.
- Zooming in does not make the picture sharper than its windows allow: a longer
  **Window** can separate closer frequencies at the cost of time detail.
  **Zero padding** places frequency bins closer together.
- With **Levels** on **Follow the view**, the brightest colour is the highest
  level among the frequencies shown. Zooming in on a band of soft sound
  therefore brings it out, also if there is loud sound elsewhere.
- What is played does not depend on the frequencies shown. To hear a band
  alone, select it.
