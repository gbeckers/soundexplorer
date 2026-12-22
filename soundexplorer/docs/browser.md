# Using the sound browser

The browser shows a recording as an oscillogram and a spectrogram that you can
zoom, select in and listen to. It opens recordings of any length at once,
because it only reads what is needed for the pixels on screen.

- [Starting it](#starting-it)
- [What you see](#what-you-see)
- [Moving and zooming](#moving-and-zooming)
- [Selecting](#selecting)
- [Playing](#playing)
- [Saving a selection](#saving-a-selection)
- [Annotations](#annotations)
- [Channels](#channels)
- [Settings](#settings)
- [All gestures and keys](#all-gestures-and-keys)

## Starting it

```
sound-browser [FILE]
python -m soundexplorer browse [FILE]
```

`FILE` can be an audio file or a sidecar describing one or more files.
Open `night.wav` to browse the audio as recorded. Open `night.sound.yaml`
to apply the sidecar's corrections and calibration. You can also use
**File ▸ Open…** (Ctrl+O) or drop either file on the window.

From Python, for example in a Jupyter notebook, any recording that you have
opened can be looked at with its `browse` method:

```python
from sound import open_sound

s = open_sound("recording.wav")
s.browse()
```

This also works for a recording that you have put together in Python from
several files. `from soundexplorer import browse` gives the same as a function,
which also takes the path of a file: `browse("recording.wav")`.

In Jupyter and IPython the window stays open while you go on working in the
notebook. In a script, `browse` waits until you close the window. The window
reads from the recording for as long as it is open, so close the window
before you close the recording. It opens on the computer that runs Python,
which is not your own if the notebook runs on a server.

The browser is also the **Browser** tab of the explorer (`sound-explorer`),
where it shows the recording that is selected in the list. It is the first
tab there, so a recording is shown as soon as you select it.

## What you see

![The browser showing an hour of a recording](images/browser-overview.png)

*A recording of an hour from the Costa Rican rainforest. The status line says
that this picture is a sample of the sound.*

From top to bottom:

- **The toolbar**: Play and Stop, the **Channel** button, and on the right the
  **Settings** button.
- **The oscillogram**: a narrow strip with the waveform. The number to its
  left is the level of the largest sample in view, in decibels relative to
  full scale. For a [calibrated channel](#calibrated-channels) it is the
  largest sample in its unit, such as `0.98 Pa`.
- **The spectrogram**: time runs from left to right, frequency from bottom
  (0) to top (half the sample rate), in kHz. The bar in the top-left corner
  shows how long a round stretch of time is at the current zoom.
- **The time axis**: time of day if the recording knows when it started,
  otherwise time since its beginning.
- **Details of the selection**: two or more lines that appear when something
  is selected (see [Selecting](#selecting)).
- **The status line**: where the pointer is (time and frequency), how much
  time is in view, and how the picture was made. It also says how much is
  selected if that is not written at the selection itself (see
  [Times and frequencies at the selection](#times-and-frequencies-at-the-selection)).

### How the picture is made

Choose **Settings ▸ Spectrogram ▸ Overview** (Ctrl+,) to change how the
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
| **no window** | Teal. The column contains audio but has no contributing window. |
| **no window · showing centre at frame …** | At high zoom, the colour comes from the indicated nearby spectrum. |

With the fixed grid, zooming in can separate consecutive spectral centres by
many pixels. The browser draws each spectrum up to half a hop on either
side, stopping at gaps. Only the column containing its centre reports a
level. A view containing no centre shows no spectrum. Zoom out or choose a
shorter window to see more centres.

The oscillogram breaks where no waveform data are available. Intentional
silence in a playback sequence has defined samples and is drawn as audio.
With automatic levels, zero power uses the lowest colour even in an entirely
silent view.

A gap shorter than a pixel can share a column with recorded audio. The
column shows the available data, but the guide says **gap** inside the
missing interval. While the previous view is still on screen after a zoom
or pan, **updating** replaces the level.

## Moving and zooming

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
sample in that channel. The status line shows its time, zero-based frame
number and signed amplitude relative to full scale (FS). Time is rounded
to microseconds at close zoom. Use the frame number for an exact position.
In a recording gap the status line shows **gap**.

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
- Zooming in does not make the picture sharper than its windows allow: for
  more detail in frequency choose a longer **Window** or more **Zero padding**
  in the settings.
- With **Levels** on **Follow the view**, the brightest colour is the highest
  level among the frequencies shown. Zooming in on a band of soft sound
  therefore brings it out, also if there is loud sound elsewhere.
- What is played does not depend on the frequencies shown. To hear a band
  alone, select it.

### If you are used to pyqtgraph

- Dragging with the left button moves the view, as there, but only in time.
- The scroll wheel zooms, as there, but only in time; with Ctrl it zooms in
  frequency.
- The right mouse button does nothing: there is no right-drag zoom and no
  context menu. Use the scroll wheel or the keys.
- There is no "auto range" button; press Home.
- Dragging the frequency axis moves the frequencies; it does not stretch
  them. Scroll on it to zoom.

## Selecting

A selection is a stretch of time, with or without a band of frequencies. It is
drawn as a rectangle in the spectrogram and as a coloured stretch in the
oscillogram.

| To select | Do this |
|---|---|
| A stretch of time and a band of frequencies | Shift + drag in the spectrogram |
| A stretch of time, all frequencies | Ctrl + drag anywhere, or Shift + drag in the oscillogram |
| Nothing (let go of the selection) | Escape, or Shift + click, or Ctrl + click |

On a Mac, Ctrl is the Command key.

![A selection of time and frequencies](images/browser-selection.png)

*A minute of the same recording, with a few calls selected between 9.5 and
15.5 kHz. The small squares mark the sides that can be dragged; the lines under
the picture describe the selection.*

### Changing a selection

You do not have to draw a selection again to correct it.

- Move the pointer onto a side of the rectangle. It turns into a resize arrow,
  and dragging moves that side. No key is needed.
- A corner moves two sides at once.
- The small squares mark the sides. You can take hold of a side anywhere
  along it, not only at the square.
- In the oscillogram, the left and right ends of the selection can be dragged
  in the same way.
- Dragging the top or bottom of a selection of all frequencies turns it into a
  band.
- Dragging a side past the opposite one turns the selection over; it does not
  disappear.

Away from the sides, dragging still moves the view.

### Times and frequencies at the selection

In the spectrogram, small labels at the sides of the selection say what it
covers:

- when it begins, at its left side, and when it ends, at its right side;
- how long it is, above it;
- its highest and lowest frequency, at its top and bottom, if you selected a
  band of frequencies. For a band that is too flat for two labels, one label
  gives both.

The labels stand outside the selection where there is room, so that they do
not cover what you selected, and move inside or to another side near the edges
of the picture. A label for which there is no free place is left out, and so
is the time of a side that is out of view. They follow while you drag. With
several channels shown they are in the channel you last clicked in.

They can be turned off in the settings (**Selection labels**), for instance if
you find them in the way; the same is said in the lines under the picture.

### Details of the selection

Under the picture, the first line says where the selection begins and ends,
how long it is, which samples (frames) it covers, and the band of frequencies
if there is one. The next line gives measurements:

- **Peak frequency**: where the spectrum is highest within the selected band.
- **Level**: the mean level within the selected band.
- **Largest sample**: the largest sample in the selected time, at any
  frequency.

Levels are in decibels relative to a sine as large as the recording can hold.
For a [calibrated channel](#calibrated-channels) the level is of what was
measured and says what it is relative to, such as `67.3 dB re 20 µPa`, and
the largest sample is given in the unit of the channel.
For a long selection the measurements are made from a sample of it; the line
then ends with `estimated from … % of it`.

Selection measurements still use their own windows relative to the
selection and subtract the mean of each window. Switching the display
overview does not change those measurements.

The text can be selected with the mouse and copied. The lines can be turned
off in the settings (**Selection details**).

## Playing

| To | Do this |
|---|---|
| Play, pause, go on | Space, or the Play button |
| Stop | The Stop button, or **Play ▸ Stop** |

- **What is played**: the selection if there is one. Otherwise playing starts
  at the left of the view and goes on to the end of the recording, or until
  you stop it.
- **Which frequencies**: if the selection has a band of frequencies, only that
  band is played, so that a soft sound is not drowned by what is above and
  below it. Turn off **Selected band only** in the settings to hear
  everything.
- **Which channel**: one channel is played, or two in stereo. With one
  channel shown it is that one; with several, see [Channels](#channels).
- A line moves through the picture at the place that is heard. When it
  reaches the right side, the view moves on to what comes next, like turning a
  page, so that you can keep watching while you listen at any zoom. If you
  move the view away from the line yourself, it stays where you put it; bring
  the line back into view and it is followed again.

To hear sounds that are too high for the ear, such as bats, set **Speed** in
the settings to a fraction. Slower is also lower: at 1/8 everything is three
octaves down. A new speed counts from the next time that playing starts.
**Gain** makes soft recordings louder.

## Saving a selection

**File ▸ Save selection as…** (Ctrl+Shift+S) writes what is selected to a new
WAVE file. The recording itself is never changed.

If you enter `morning`, the browser adds `.wav`. It also accepts `.wave` and
`.bwf`. Before saving, it checks both the audio filename and the matching
sidecar, even if only one of them exists.

**Check the filenames before confirming replacement.** For example, saving
`morning.wav` can replace or remove `morning.sound.yaml`. The old sidecar
might contain calibration or describe several files. Its contents are lost
if you proceed. Choose **Cancel** and use a new name to keep both files.
The browser refuses to replace source files of the open recording.

- **What is written**: the selected time, of all channels and of all
  frequencies. A band of frequencies in the selection is not cut out: the
  file holds the sound as it was recorded.
- **How**: the samples are copied as they are in the recording, in the same
  format (for instance 24-bit), so nothing is lost and nothing is converted.
- **The name** that is proposed is that of the recording with the time at
  which the selection starts, for instance `night_041210.wav`.
- **What the file knows**: when it starts, to the sample, if the recording
  knows that; the names of the channels; the description, recordist, notes,
  copyright and location of the recording; and which part of which files it
  was made from. Other programs can read this too (it is a Broadcast Wave
  file with an iXML chunk).
- **A sidecar next to it**, with the same name and `.sound.yaml`, is written
  if there is something that a WAVE file cannot say, such as the time zone,
  the unit of a channel, or the microphones. Keep the two together. Without
  anything of the kind the export needs no sidecar.
- **Gaps**: if nothing was recorded in a part of the selection, you are asked
  whether to write silence there.

Use **Stop** in the progress window to cancel a long save. The status
line reports when the export is complete. A hidden file ending in `.lock`
can remain after saving audio, annotations or a Raven table. The `sound`
library uses it to coordinate writers. Its presence alone does not mean
that a save is still running.

In the explorer the new file appears in the list if it
is in the folder that is shown.

To make one file of a recording that consists of several, select all of it,
or use `Sound.write` in Python (see
[Reading recordings in Python](https://github.com/gbeckers/sound/blob/main/docs/library.md)).

## Annotations

An annotation marks a point or an interval in a recording. You can give it a
label, such as `song`, and a note. The browser offers labels you have used
before in the recording.

- To mark an interval, select a stretch of time and optionally a frequency
  band. Choose **File ▸ Annotate selection…** (Ctrl+L).
- To mark an instant, right-click at the time you want and choose
  **Annotate point here…**. The browser rounds the position to the nearest
  frame boundary. Zoom in first for precise placement.

![Two annotations in the spectrogram](images/browser-annotations.png)

*Two annotations in the minute shown before.*

The spectrogram shows intervals as dashed outlines and points as vertical
lines. Right-click a marker to edit its label and note or remove it. For an
interval, you can also select the marked region to listen to it or measure it.
Hide the markers by clearing **Annotations** in the settings.

### Where annotations are saved

The browser saves each edit immediately beside the source you opened.
Opening `night.wav` uses `night.wav.annot.json`. Opening `night.sound.yaml`
uses `night.sound.yaml.annot.json`, even if the sidecar describes only
`night.wav`. These files are independent. The browser ignores the older
`night.annot.json` name.

New documents record the source and its layout. When opening an existing
document, the browser checks the layout, frame bounds and channel indices.
For example, if you reorder the segments of a recording, the browser reports
the mismatch and protects the document from editing. These checks do not
compare audio samples.

The status line identifies documents from a different source with a compatible
layout. It also warns about unbound documents, for which only bounds can be
checked. Verify that these annotations belong to the recording before editing.
Edits preserve the original association.

Times are frame positions and frequency bounds are fractions of the sample
rate. A sample rate correction therefore keeps the markers on the same
samples. See the [annotation format](https://github.com/gbeckers/sound/blob/main/docs/annotation-format.md)
for details on IDs, coordinates, user metadata and application extensions.

### Exporting intervals

To use the annotations in Raven (Raven Pro or Raven Lite), choose **File ▸
Export annotations for Raven…**. It writes a selection table,
`night.Table.1.selections.txt`, in seconds and hertz, that Raven opens on the
recording; the label is in its **Label** column and the note in **Note**.
The table is a copy for Raven: the annotations file stays what the browser
reads and writes, so export again after you change annotations.
The browser adds `.txt` if you omit the extension and rejects other
extensions. It asks before replacing an existing table. A recording and
its sidecar can suggest the same table name even when their annotations
differ. Use distinct names to keep both exports.

Raven export requires intervals. If the document contains any points,
the browser explains why it cannot export them and leaves the target untouched.

Raven reads the audio files themselves and knows nothing of a sidecar. The
table is therefore written by the sample rate that the files state, also when
the sidecar corrects it, so that the selections are in the right place in
Raven. For the same reason, time between the files of a recording in which
nothing was recorded is not counted.

Points and intervals created in the browser apply to all channels.
A marker assigned to one channel by another program appears only in that channel.

### Annotations made by other programs

Other programs keep more in an annotations file than the browser makes: the
[Soundlab](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/lab.md) marks songs and the syllables in them, each with its
**level**, the annotation it is a **part of**, and **flags**. The browser
shows such annotations as they are:

- an annotation that others are parts of is drawn as a bar along the top of
  the spectrogram, with its label, over a light band;
- flags are marked by their first letter at the bottom of an interval;
- **pointing at an annotation** says what it is: its level and label, what it
  is a part of, how many parts it has, its flags and its note. The menu of
  the right mouse button says the same.

Editing a label or note preserves the annotation ID, hierarchy, user metadata
and application extensions. To avoid breaking parent links, you can remove a
parent only after removing its parts. Ctrl+Z undoes an annotation edit and
Ctrl+Shift+Z redoes it. Tool settings are kept separately from that history.

Use `sound-browser --variant NAME` to keep a separate document, for example
`night.wav.joan.annot.json` for the variant `joan`.

## Channels

The **Channel** button shows which channels you are looking at. Click it for a
menu:

- **All channels** shows every channel.
- Below it is each channel with a tick mark. Click a channel to add it or take
  it away; the menu stays open so that you can tick several. Click outside the
  menu to close it. The last tick cannot be removed.

With several channels shown:

- They are stacked, each with its own oscillogram and spectrogram and its name
  in the top-right corner. There is one time axis at the bottom.
- They are drawn to the same scale, in colour and in the height of the
  oscillogram, so that a sound that is louder in one channel looks louder
  there.
- A thin vertical line follows the pointer through all channels, to compare
  when something happens in each.
- A selection is the same in all channels. You can make it or change it in any
  of them.
- The details of the selection have one line of measurements for each channel,
  beginning with its name. Comparing the levels tells you in which channel a
  sound was louder.

![Two channels, one below the other](images/browser-channels.png)

*Both channels of the recording. The selection is in both, there is a line of
measurements for each, and `ch1` is highlighted: it is the one that is played.*

### Which channel is played

The channel you last clicked in is the one that is played. Its name in the
corner is highlighted. Any click with the left button counts, also the start
of a drag. Clicking in another channel while sound is playing switches to that
channel.

### Stereo

Tick **Stereo** in the settings to hear two channels at once, one in each ear.
It counts when more than one channel is shown:

- With two channels shown, both are played: the upper one on the left, the
  lower one on the right.
- With more than two, it is the channel you last clicked in and the one shown
  below it. If you clicked in the lowest one, it is that one and the one above
  it. The upper of the two is always on the left.
- Both names are highlighted, and say **left** and **right**.

To hear two channels that are not next to each other, show only those two.
With one channel shown, or with **Stereo** off, one channel is played and you
hear it on both sides. All of this can be changed while sound is playing.

Each spectrogram gets less height as you add channels, so with many channels
tick only the ones you want to compare.

## Settings

![The settings panel](images/browser-settings.png)

The **Settings** button (Ctrl+,) shows or hides a panel on the right. Settings
are kept between sessions. Each has a tooltip.

**Spectrogram**

- **Overview** controls the display scan. Use **Progressive** for quick
  browsing. Try **Complete** with **Maximum** to look for brief sounds.
  Large views can take time to rescan after panning or zooming. Changing
  this setting leaves selection measurements and playback unchanged.
- **Window**: samples in each window that a spectrum is taken of (256 to
  4096). More shows frequency more finely and time less finely.
- **Zero padding**: draws the spectrum more smoothly along frequency. It does
  not tell frequencies apart any better and takes more work.
- **Show**: what a pixel shows of the windows read for it. **Mean** shows the
  background; **Maximum** brings out short sounds, which is useful when zoomed
  far out.

**Colours**

- **Colormap**: the colours used.
- **Levels**: with **Follow the view**, the highest colour is the highest
  level in view, and **Range** sets how many decibels below it the lowest
  colour is. The same sound can then get another colour when you zoom or move.
  With **Fixed**, colours run from **Lowest** to **Highest** and mean the same
  level wherever you look, so that views can be compared. For
  [calibrated channels](#calibrated-channels) the fixed levels are set apart,
  as **Highest, calibrated** and **Lowest, calibrated**.

**Playing**

- **Speed**: from 2 × down to 1/32.
- **Gain**: how much louder sound is played than it was recorded. What gets
  louder than full scale is cut off, which you hear as distortion.
- **Selected band only**: see [Playing](#playing).
- **Stereo**: play two of the channels shown, left and right; see
  [Stereo](#stereo).

**Also show**

- **Scale bar**: the bar of a round duration in the top-left corner of the
  spectrogram.
- **Selection labels**: see
  [Times and frequencies at the selection](#times-and-frequencies-at-the-selection).
- **Selection details**: see [Details of the selection](#details-of-the-selection).
- **Annotations**: see [Annotations](#annotations).
- **Pointer guides**: two lines that cross where the pointer is in the
  spectrogram, with the frequency and the level there written beside it, for
  example `3.42 kHz · -41.7 dB`. With several channels shown, the line of the
  time goes through all of them and the level is that of the channel you
  point in.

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

### Calibrated channels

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

## All gestures and keys

**Mouse**

| Gesture | What it does |
|---|---|
| Scroll | Zoom in or out at the pointer |
| Scroll sideways, or Shift + scroll | Move earlier or later |
| Drag | Move earlier or later |
| Ctrl + scroll, or scroll on the frequency axis | Zoom in or out in frequency at the pointer |
| Drag the frequency axis | Move to higher or lower frequencies |
| Double-click the frequency axis | All frequencies |
| Right button | Annotate the selection; on an annotation, select what it marks, edit its label and note, or remove it |
| Drag a side or corner of the selection | Change the selection |
| Shift + drag in a spectrogram | Select time and frequencies |
| Shift + drag in an oscillogram | Select time |
| Ctrl + drag | Select time |
| Shift + click, Ctrl + click | Let go of the selection |
| Click in a channel | Make it the channel that is played (with **Stereo**: it and the one below it) |

**Keys**

| Key | What it does |
|---|---|
| Space | Play, pause, go on |
| Left, Right | Move by a fifth of the view |
| Up, `+` | Zoom in |
| Down, `-` | Zoom out |
| Home, Ctrl+0 | Whole recording |
| Enter, Ctrl+E | Zoom to the selection |
| Shift + Enter, Ctrl+Shift+E | Zoom to the selection, also in frequency |
| Ctrl + Up, Ctrl + Down | Zoom in or out in frequency |
| Page Up, Page Down | Move to higher or lower frequencies |
| Ctrl+Shift+0 | All frequencies |
| Escape | Let go of the selection |
| Ctrl+, | Show or hide the settings |
| Ctrl+O | Open a file |
| Ctrl+Shift+S | Save the selection as a new file |
| Ctrl+L | Annotate the selection |
