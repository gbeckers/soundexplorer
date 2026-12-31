# Browse a folder of recordings

The explorer shows a folder of recordings. On the left is a list of the audio
files in it; on the right is what you select there, in three tabs: its sound,
what is known about it, and its description.

It is the program to start with when you come home with a card full of files.

## Starting it

```
sound-explorer
sound-explorer ~/recordings/rara_avis_2013
```

Without a folder it shows the one that was open last time. **File ▸ Open
folder…** (Ctrl+O) chooses another, and you can also drop a folder on the
window. Dropping a file shows its folder with that file selected.

![The explorer with a recording of a night selected](images/explorer-overview.png)

*A night in the Costa Rican rainforest that the recorder cut into six files.
The first row is a sidecar that describes them as one recording of thirteen
hours; it is selected, and the Browser tab shows thirteen hours.*

## The list

The list holds only what the explorer can do something with: folders, audio
files and sidecars. Other files, and files and folders whose names begin with a
dot, are left out. A folder is read when you open it.

A **sidecar** is a small text file that describes a recording: which audio
files it is made of, and what the files do not say or say wrongly. Its name
ends in `.sound.yaml`. See [Describing a recording](editor.md).

By default the list shows **Name** and **Size**. Sizes come from the file
system without opening each recording. For a sidecar the size is that of
the description file itself.

Choose **View ▸ Show recording details** to add the following columns.
The explorer remembers this choice next time you start it.

| Column | What it says |
|---|---|
| Duration, Channels, Sample rate | Of an audio file as it is, of a sidecar the whole recording that it describes |
| Start | When the recording began, if the file knows |
| Sidecar | For an audio file, the sidecars in the same folder that use it; for a sidecar, how many files it describes |

The explorer fills in sizes and details in the background, starting with
visible rows. You can select a recording or open another folder while it
works. Opening another folder cancels pending requests. Turn off **Show
recording details** to stop opening files for the list, especially on slow
storage. A read already in progress may take time to finish.

If a file cannot be read, rest the pointer on the red message to see why.

**File ▸ Reload** (F5) reads the folder again, after you added or removed files
outside the explorer.

In the [rainforest example](first-recording.md), all six files report
2 August at 21:46. The sidecar gives the corrected start in September.
Scroll the list horizontally to see columns that do not fit.

## The three tabs

What you select in the list is shown in the tab that is in front. A tab is only
filled when you look at it, so selecting a file is quick whichever tab is in
front.

**Browser** lets you [listen and zoom](browser.md),
[measure a selection](selection.md), [mark a call](annotations.md) or
[save an excerpt](export.md). Select a sidecar to see several files
as one recording.

**Info** lists everything that is known about the file or sidecar; see
[Using the inspector](inspector.md). **Edit ▸ Copy selected info rows**
(Ctrl+C) and **Copy all info as text** (Ctrl+Shift+C) put it on the clipboard.

![The Info tab](images/explorer-info.png)

**Sidecar** is where you describe a recording; it is the
[sidecar editor](editor.md). What it shows depends on what is selected:

| Selected | The Sidecar tab shows |
|---|---|
| A sidecar | That sidecar, to change |
| An audio file that has a sidecar of its own (`night.sound.yaml` for `night.wav`) | That sidecar |
| An audio file without one | A new sidecar for that file, not saved yet |
| Several audio files | A new sidecar that makes them one recording |

The title of the tab gets a star while there are changes that are not saved.
**Sidecar ▸ Save** (Ctrl+S) writes the changes and selects the saved sidecar.
The Browser and Info tabs then show the recording with those changes.
Select the audio file again to see it as recorded. If you select
something else while there are unsaved changes, the explorer asks first.

## Making one recording of several files

Recorders cut long recordings into files, and some write a file for each
microphone. To describe such files as one recording:

1. Select them in the list: click the first and Shift + click the last, or
   Ctrl + click one by one.
2. Look at the **Sidecar** tab. Check the proposed segments in filename
   order and which files are stacked as channels within each segment.
3. Change what is not right (see [Describing a recording](editor.md)), and
   save. The explorer proposes a name made of the first and the last file, such
   as `LS_50249-LS_50254.sound.yaml`.

The `sound` package proposes a separate segment for each multichannel file.
Within a folder, mono files with the same known start time are stacked only
if they all have the same frame count and sample rate. Files without a start
time stay separate. Use **Stack as channels** for simultaneous recordings
that the editor kept apart. Older versions of `sound` can also stack stereo
files with repeated timestamps.

### Find split recordings from an Olympus LS-5

Select the WAV files or their folder. Leave any existing `.sound.yaml`
files out of the selection. Choose **Sidecar ▸ Find Olympus split recordings…**
or use the file list's right-click menu. This command requires a version
of `sound` with `sound.olympus`. If there are several likely takes, choose
one. Review the recorder clock, audio duration and file list before opening
an unsaved draft. Edit the draft and save it as usual.

The search looks for matching start and end timestamps within one folder,
consecutive embedded file numbers and compatible stereo PCM formats.
Except for the last file, segments must have equal lengths and be within
1 MiB below the 2 GiB audio limit. Renaming files does not change their
embedded order. The search omits single files and ambiguous groups.
It cannot tell whether the selection is missing the beginning or end.

The suggested segments follow one another without gaps. Check dates against
your notes. A difference between elapsed clock time and audio duration can
include pauses and does not establish a sample rate correction.

### Check the arrangement

| What the recorder did | What to check in the Sidecar tab |
|---|---|
| Split a continuous recording | One segment per successive file, in recording order. Choose **One directly after the other**. Use **Unstack** if the recorder repeated timestamps. |
| Recorded microphones in separate files at the same time | One segment per take. Select simultaneous files and use **Stack as channels**. Check the microphone order in every segment. |
| Stopped between takes | If the timestamps are reliable, choose **By the time in each file (gaps allowed)**. Check the resulting gaps against your notes. |

Check the total duration and channel count at the bottom before saving.
An individual [segment start or offset](editor.md#where-the-segments-are-in-time)
can change where the segment falls on the timeline.

### Whole folders

Some recorders make a folder for every take. Select the folders, or folders
and files together, and choose **New recording from selection** in the menu of
the right mouse button, or in the **Sidecar** menu (Ctrl+Shift+N). All audio
files in those folders, and in folders within them, are arranged in the same
way.

![Six folders of a recorder made into one recording](images/explorer-new-recording.png)

*Six takes of a recorder that writes a folder for each take, with a file for
each of its six tracks. Together they are one recording of six segments and six
channels. The line at the bottom says what it amounts to; nothing is written
until you save.*

If the selection holds more than 200 audio files the explorer asks whether you
mean it.

## What is written, and where

Saving a sidecar writes the description. Annotations are saved immediately.
Use [What happens to my files?](files.md) to identify the files you need
when moving a recording or sharing an excerpt.
