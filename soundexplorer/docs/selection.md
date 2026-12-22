# Select and measure a sound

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

*A minute of rainforest audio, with a few calls selected between 9.5 and
15.5 kHz. The small squares mark the sides that can be dragged; the lines under
the picture describe the selection.*

## Changing a selection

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

## Times and frequencies at the selection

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

## Details of the selection

Under the picture, the first line says where the selection begins and ends,
how long it is, which samples (frames) it covers, and the band of frequencies
if there is one. The next line gives measurements:

- **Peak frequency**: where the spectrum is highest within the selected band.
- **Level**: the mean level within the selected band.
- **Largest sample**: the largest sample in the selected time, at any
  frequency.

Levels are in decibels relative to a sine as large as the recording can hold.
For a [calibrated channel](settings.md#calibrated-channels) the level is of what was
measured and says what it is relative to, such as `67.3 dB re 20 µPa`, and
the largest sample is given in the unit of the channel.
For a long selection the measurements are made from a sample of it; the line
then ends with `estimated from … % of it`.

Selection measurements still use their own windows relative to the
selection and subtract the mean of each window. Switching the display
overview does not change those measurements. For a repeatable comparison
with measurements in a notebook, check the window placement, frequency
band and channel. [Soundlab's guide to spectrograms](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/analysis.md#which-spectrogram-should-i-use)
explains why a browser reading can differ from a peak frequency contour.

The text can be selected with the mouse and copied. The lines can be turned
off in the settings (**Selection details**).

## Use the selection

Press Space to [listen](browser.md#playing), Ctrl+L to [label an interval](annotations.md)
or Ctrl+Shift+S to [save the selected time](export.md). A selection alone
is temporary. Press Escape to clear it. Saved annotations remain.
