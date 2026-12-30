# Display and playback settings

![The settings panel](images/browser-settings.png)

The **Settings** button (Ctrl+,) shows or hides the panel on the right.
Click any heading to fold or unfold that section. You can also press Tab to
focus a heading and Space to toggle it. Folding hides the controls and leaves
their values in effect.

Initially **Spectrogram** and **Colour scale** are open. Click **Playback** for
listening options or **Overlays** for guides, labels and selection details. The
browser remembers which sections you leave open between sessions. If the
controls still extend below the window, scroll within the panel.

## Spectrogram

- **Overview** controls [how the picture is made](overview.md). Use **Progressive** for quick
  browsing. Try **Complete** with **Maximum** to look for brief sounds.
  Large views can take time to rescan after panning or zooming. Changing
  this setting leaves selection measurements and playback unchanged.
- **Window (ms)** sets the duration used for each spectrum. Choose a preset
  or type a positive number, such as `7.5`, and press Enter or leave the
  field. Shorter windows show rapid changes more clearly. Longer windows
  help distinguish nearby frequencies.
- **Zero padding**: draws the spectrum more smoothly along frequency. It does
  not tell frequencies apart any better and takes more work.
- **Show**: what a pixel shows of the windows read for it. **Mean** shows the
  background; **Maximum** brings out short sounds, which is useful when zoomed
  far out.

The default is **10 ms**. At 44.1 kHz this gives 441 frames, as shown
above. Open a 96 kHz recording and the same setting gives 960 frames.
The browser uses the effective sample rate, including any sidecar
correction, and rounds to the nearest whole frame (ties to even).

The number below the control is the window actually used, before zero
padding. The browser limits it to 4–8192 frames and shows the resulting
duration if a limit applies. It keeps your requested duration for the
next recording. Changing the window also affects the spectral measurements
of a [selection](selection.md).

## Colour scale

- **Colormap**: the colours used.
- **Levels**: with **Follow the view**, the highest colour is the highest
  level in view, and **Range** sets how many decibels below it the lowest
  colour is. The same sound can then get another colour when you zoom or move.
  With **Fixed**, colours run from **Lowest** to **Highest** and mean the same
  level wherever you look, so that views can be compared. For
  [calibrated channels](#calibrated-channels) the fixed levels are set apart,
  as **Highest, calibrated** and **Lowest, calibrated**.

## Playback

- **Speed**: from 2 × down to 1/32.
- **Gain**: how much louder sound is played than it was recorded. What gets
  louder than full scale is cut off, which you hear as distortion.
- **Selected band only**: see [Playing](browser.md#playing).
- **Stereo**: play two of the channels shown, left and right; see
  [Stereo](channels.md#stereo).

## Overlays

- **Scale bar**: the bar of a round duration in the top-left corner of the
  spectrogram.
- **Selection labels**: see
  [Times and frequencies at the selection](selection.md#times-and-frequencies-at-the-selection).
- **Selection details**: see [Details of the selection](selection.md#details-of-the-selection).
- **Annotations**: see [Annotations](annotations.md).
- **Pointer guides**: the vertical line follows time through every
  oscillogram and spectrogram. When you [inspect individual samples](browser.md#inspecting-individual-samples)
  over a waveform, it snaps to the nearest visible sample. Over a
  spectrogram, the horizontal line marks the same frequency in every
  visible channel. Each label shows that frequency and the channel's own
  level, for example `3.42 kHz · -41.7 dB`. Check the reference units
  before comparing [calibrated channels](#calibrated-channels).

![Guides at the pointer](images/browser-guides.png)

*The guides on the loud band at 6 kHz.*

  The level is in decibels relative to a sine as large as the recording can
  hold, as the colours are. It is the level of the pixel under the pointer:
  of one frequency band of the spectrogram, over the time that the pixel
  stands for. So it depends on the **Window** setting, and on **Show**:
  the mean or the highest of what was read for that pixel. A pure
  tone centred on a frequency bin reads as its own level. The display
  uses a floor of −200 dB relative to full scale for zero power. Zoom in
  until the complete overview has finished for a closer look.

  For a [calibrated channel](#calibrated-channels) the level is that of what
  was measured, and the label says what it is relative to:
  `3.42 kHz · 67.3 dB re 20 µPa`.

## Calibrated channels

The sidecar of a recording can say what the samples of a channel stand for,
with a `scale` and a `unit`: a sample as large as the recording can hold is
`scale` of `unit`.

```yaml
channels:
  - name: mic
    scale: 2.0
    unit: Pa
```

For such a channel the browser shows what was measured instead of how much of
the recorder's range was used:

- **Levels**, at the guides and of a selection, are in decibels relative to
  20 µPa if the unit is `Pa`, which is the reference for sound in air, and
  relative to 1 of the unit otherwise. A hydrophone channel whose scale is
  stated in `µPa` so reads in dB re 1 µPa, the reference for sound in water.
  What a level is relative to is written after it. The references are
  effective (RMS) values: a sine with an amplitude of 1 Pa reads 91 dB re
  20 µPa.
- **The largest sample**, beside the oscillogram and of a selection, is given
  in the unit. Beside the oscillogram there is little room: a number too long
  for it, with several channels shown, gives way to decibels relative to full
  scale.
- **Colours and oscillograms** of channels that are shown together are to one
  scale of what was measured: the same colour is the same sound level, also
  when one microphone was recorded with more gain than the other. Channels
  that are not calibrated, or are relative to something else, keep a scale of
  their own.
