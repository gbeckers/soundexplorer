# Save an audio excerpt

[Select a stretch of time](selection.md) in the browser.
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
- **Sample format** follows the source encoding when the files share
  one that can represent the samples. Otherwise the writer uses
  floating-point samples.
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
  whether to write silence there. If you agree, that silence becomes
  audio in the excerpt. Keep the original description to identify gaps.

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

To share just the times, frequencies and labels, [export a Raven table](annotations.md#exporting-intervals).
See also [What happens to my files?](files.md).
