# Mark sounds and export annotations

An annotation marks a point or an interval in a recording. You can give it a
label, such as `song`, and a note. The browser offers labels you have used
before in the recording.

- To mark an interval, [select a stretch of time](selection.md) and optionally a frequency
  band. Choose **File ▸ Annotate selection…** (Ctrl+L).
- To mark an instant, right-click at the time you want and choose
  **Annotate point here…**. The browser rounds the position to the nearest
  frame boundary. Zoom in first for precise placement.

![Two annotations in the spectrogram](images/browser-annotations.png)

*Two labelled intervals in a minute of rainforest audio.*

The spectrogram shows intervals as dashed outlines and points as vertical
lines. Right-click a marker to edit its label and note or remove it. For an
interval, you can also select the marked region to listen to it or measure it.
Hide the markers by clearing **Annotations** in the settings.
With the browser active, Ctrl+Z undoes an annotation edit and
Ctrl+Shift+Z redoes it.

Points and intervals created in the browser apply to all channels.
A marker assigned to one channel by another program appears only in that channel.

## Import Olympus index marks

Open the WAV file or recording sidecar and choose **File ▸ Import Olympus
index marks…**. This command requires a version of `sound` with
`sound.olympus`. Review the destination and choose **Show Details** to
check each mark before saving. One **Undo** removes the whole import.

The browser converts each mark's milliseconds to the nearest frame using
the file's original sample rate, then adds the segment's frame offset.
It assumes positions are local to each file. Check this convention before
importing marks from split recordings. For stacked files, open the individual
files instead. A position beyond the end of its file stops the import.

Each point keeps the recorder model, source filename, embedded file number,
index slot, original milliseconds and segment offset in its `olympus`
extension. Importing again skips matching entries even after a label edit.

## Where annotations are saved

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

## Exporting intervals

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

## Use your marks for analysis

Keep the recording, its sidecar if used and the matching `.annot.json`
document. You can use these files directly without exporting a Raven table.

- [Soundlab in Python](https://github.com/gbeckers/soundexplorer/blob/main/soundlab/docs/annotations.md)
  shows how to measure labelled intervals and keep their original IDs.
- [Notelab](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#importing-annotation-files-from-sound)
  imports intervals as notes for a batch analysis. It skips points.
  If a WAVE file and its correction sidecar each have annotations,
  choose which document to import. Notelab skips ambiguous pairs.

## Annotations made by other programs

Other programs can store additional information. For example,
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
parent only after removing its parts. Tool settings are kept separately
from annotation undo history.

Use `sound-browser --variant NAME` to keep a separate document, for example
`night.wav.joan.annot.json` for the variant `joan`.
