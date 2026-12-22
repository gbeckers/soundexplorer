# What happens to my files?

Browsing, playing and selecting leave your audio unchanged. A selection
lasts only while you work with it. To come back to it, add an annotation.
To listen to it in another program, save an excerpt.

## Which files should I keep?

Suppose you have `night.wav` and corrected its start time in `night.sound.yaml`.

| File | When it is written | What it contains |
|---|---|---|
| `night.wav` | By your recorder | Original samples and embedded information |
| `night.sound.yaml` | When you save a [sidecar](editor.md) | References to the audio and your description or corrections |
| `night.wav.annot.json` | When you [mark](annotations.md) the WAVE file directly | Annotations on the original file |
| `night.sound.yaml.annot.json` | When you mark the sidecar | Annotations on the recording described by the sidecar |
| `call.wav` and sometimes `call.sound.yaml` | When you [save an excerpt](export.md) | Audio for the selected time and any accompanying metadata |
| `night.Table.1.selections.txt` | When you [export intervals to Raven](annotations.md#exporting-intervals) | A snapshot of the annotations for use in Raven |

The two annotation documents are independent. If your marks seem to
have disappeared, check whether you opened the WAVE file or its sidecar.
Also check **Settings ▸ Annotations** and the status line for a warning.
A named annotation variant has its own file, such as `night.wav.joan.annot.json`.

## What changes immediately?

- **Sidecar edits** wait for **Sidecar ▸ Save**. A star on the tab marks
  unsaved changes. Saving a changed sidecar rewrites its YAML, including
  removal of hand-written comments. Use **Sidecar ▸ Save as…** to keep
  another version.
- **Annotation edits** are saved immediately beside the source. With the
  browser active, Ctrl+Z undoes an edit and Ctrl+Shift+Z redoes it.
- **Exports** are separate copies. Later changes to annotations do not
  update a Raven table. Export again to refresh it.

## Before replacing a file

For a WAVE export check **both** the audio and matching sidecar names.
Saving `call.wav` can replace or remove an existing `call.sound.yaml`
even if `call.wav` does not exist. That sidecar might describe several
other files. Choose a new name to preserve both. The browser protects
the open recording's source files.

Check the destination of a Raven table too. A recording and its sidecar
can suggest the same table name even when they have different labels.

## Moving or sharing a recording

Keep the audio, sidecar and annotation documents together. A sidecar
can refer to files in other folders. Preserve their relative paths when
copying the collection. Open the copy and check the duration, channels
and annotations before relying on it. If the browser reports a changed
layout, [check the source association](annotations.md#where-annotations-are-saved)
before editing.

For an excerpt, include its companion sidecar if one was written.
Check the exported metadata before sharing, especially location and
recordist information. A hidden `.lock` file can remain after a save.
Its presence alone does not mean a save is in progress.
