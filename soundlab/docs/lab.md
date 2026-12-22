# Using the sound lab

Soundlab finds the edges of a sound in a rough selection and splits a run
of sounds into individual events. The [Python functions](#in-python) work
in scripts and notebooks without a desktop environment.

The optional [desktop application](installing.md) adds an **annotation mode**
to the [explorer](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/explorer.md)
and its [browser](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/browser.md).
It uses the same analysis functions and lets you review the results as you work.

The lab is in development. What it finds and the settings it finds it with
can change from one version to the next. Each annotation keeps all that its
edges were found with, so that what was done stays known.

## Starting the desktop application

After installing `soundlab[gui]`, run the following command.

```
soundlab [FOLDER or FILE]
```

You can also use `python -m soundlab`. It opens as the explorer does: a folder of
recordings on the left, and the one you choose on the right. Without a
folder, the one that was open last time is shown again. The lab's tools are
in the **Annotate** menu, and its settings in the **Annotation** section at
the end of the settings panel (the **Settings** button, or Ctrl+,).

From Python, `soundlab.lab.LabBrowserWindow` is the browser of one recording
with the same tools.

## Annotation mode

For marking many parts of a recording, such as each syllable of a bird's
song, choose **Annotate ▸ Annotation mode** (Ctrl+M). You start in **song mode**.

1. **Shift-drag a box around a song** in the clearest channel. Include a
   little time before and after the song. The box sets the frequency band
   and the time range to search.
2. **Shift-drag across a quiet interval** before or after the song. Only the
   horizontal extent matters. The amber hatching shows the reference in
   the song's band and channel. Choose background typical of the song,
   avoiding reverberation and calls from other birds. The interval may lie
   inside the rough box as long as it stays outside the accepted song.
3. **Check the edges.** Soundlab snaps the song as soon as you finish the
   second drag. The dotted box shows the original search. Drag the edges
   of the selection to correct them, or press Ctrl+3 and Shift-drag to
   try another reference. You can add a label with a letter or digit and
   flags with Shift and a letter.
4. **Press Enter** to save the song and its reference together. Continue
   marking songs or press Ctrl+2 to [review the selected song](#reviewing-a-song).

When the background is stable, press **Ctrl+Shift+3** after drawing a song
to copy the preceding song's reference on the same channel or all channels.
Soundlab measures that interval in the new song's band. Each song keeps
its own copy, so editing one leaves the others unchanged.

Each window starts with **Explicit reference**. For a quicker survey,
choose **Automatic margins** under **Song snapping**. The first drag then
snaps the song using the two ends of the rough box. This choice applies
to new searches in that window. Ctrl+3 still lets you supply a reference.

Tab saves the current song and places another box of the same size, band
and channel after it. Move the box or press Enter to start the next search.

For **free syllable annotation**, press Esc to clear the selection, then
Ctrl+2. The lab links each new syllable to the shortest song containing its
midpoint on the same channel or on all channels. If no song qualifies, the
lab saves the syllable without a parent and tells you. Ctrl+1 returns to songs.

In free syllable mode, draw one box around a trill to see where Ctrl+R
would split it. Cyan bars appear when the lab finds multiple events.
Ctrl+Shift+R toggles this preview. Splitting an existing interval at its
own level replaces it. You cannot replace or delete a song with linked
syllables.

With a saved song selected or during review, **Ctrl+3** lets you replace
its reference. Shift-drag, then press Enter to save or Esc to cancel.
Review refreshes the proposal with your local settings. The saved song
edges and existing syllables retain their original estimates. Use
Shift+Enter on the song to find its edges again.

Without a song selected, Ctrl+3 marks a standalone noise interval for
free annotation. Enter saves it as drawn. Point annotations can be
selected and labelled. Only intervals can be searched or split.

Below the picture, a **strip** shows the first annotation of each label at
the level that is marked, with how often the label is used. All are drawn to
one scale of time and of frequency, so that a sound that is higher, lower,
shorter or longer than another looks so. Compare a new sound with them
before you give it a label; the label you are about to give is outlined, and
a click on one chooses that annotation.

Songs are drawn as a bar along the top of the spectrogram, with their label,
over a light band; a focal song in orange. Noise is hatched. A box whose
edges were placed by hand is orange, and flags are marked by their letter at
the bottom of a box. **Annotate ▸ Show songs**, **Show syllables** and **Show
noise** hide or show each level.

Click an annotation to **choose** it: a label or flag typed then is its own,
its edges can be dragged, Delete removes it, and Space plays it, in its band
and channel. Shift+Enter **looks in it again**: it becomes a box being made,
with room around it, and its edges are found with the settings as they are
now, which can then be changed while you watch, or split with Ctrl+R. Of
what is found in the room, only what overlaps the annotation is taken, not
the sounds next to it. Enter keeps it in place of the annotation, with its
label, flags and note; Esc leaves the annotation as it was. `[` and `]` choose the one before and after. Ctrl+Z takes back
any change to the annotations, and Ctrl+Shift+Z makes it again.

| Key | In annotation mode |
|---|---|
| Shift + drag | Draw the rough box, then the background interval for a song |
| Enter | Keep the box (a box placed with Tab: look in it first) |
| Shift + Enter | Look again in the annotation chosen, with the settings as they are now |
| Tab | Keep it, and place the next |
| Esc | Let go of the box or the annotation chosen |
| A letter or digit | The label of the box, or of the annotation chosen, and of those that follow |
| Shift + O, B, L, S, G, Z | Flags: overlapped, uncertain-boundary, uncertain-label, shifted, graded, buzz |
| Shift + T, I, W, C, N, F | Flags: uncertain-type, incomplete, other-bird?, continuous, window, focal |
| Ctrl + 1, 2, 3 | Mark songs, review or mark syllables, select background |
| Ctrl + Shift + 3 | Reuse the preceding song’s reference for the new song |
| Ctrl + R | Apply the song proposal or split a box automatically |
| Ctrl + Shift + drag | During review, insert a syllable without snapping |
| Ctrl + K | During review, split the saved syllable under the pointer |
| `Ctrl+[` and `Ctrl+]` | During review, merge the selected syllable with the previous or next one |
| Ctrl + Shift + R | Toggle the free syllable split preview |
| `[` and `]` | Choose the annotation before or after, of the level marked |
| Delete | Remove the annotation chosen |
| Ctrl + Z, Ctrl + Shift + Z | Undo, redo |

The lab saves each automatic estimate with its search box, settings,
effective sample rate and measured background. If you drag an edge before
or after pressing Enter, the accepted box is marked as manual. Further
corrections retain the most recent automatic estimate. You can repeat that
estimate with `find_again` even if you have moved or deleted the noise
interval. See [In Python](#in-python) and the [boundary format](boundaries.md).

Started as `soundlab --annotator NAME`,
the lab starts in annotation mode and writes that name with each annotation;
`--variant NAME` keeps them in a file of their own,
`<filename>.<NAME>.annot.json`, apart from those of others.

## Reviewing a song

For independent annotation, choose **Annotate ▸ Manual syllable review**
**before opening the first song**. A new window starts in assisted mode.

Select a saved song and press Ctrl+2. You can also right-click its bar
and choose **Review song** or **Review song manually**, depending on the
mode, or use **Annotate ▸ Review song**.
The menu uses the selected song or the parent of the selected syllable.
With no selection, it offers a choice when there are several songs.

The browser zooms to the song and dims the other song bars. If a song
belongs to all channels of a multichannel recording, choose an analysis
channel in the review controls. The number in parentheses is the channel
name used by the browser. The recording itself and the focal flag stay
unchanged.

### Manual syllable review

Check that the review bar says **Manual review**. Shift-drag across each
syllable and press Enter to keep it or Esc to cancel. The song supplies
the frequency band and channel. No background reference is required.
Soundlab runs no syllable detector and shows no cyan proposals. Automatic
splitting and recalculation are unavailable. You can still play, label,
[split or merge by hand](#correcting-saved-syllables), adjust boundaries,
undo edits and record the same review decisions as in assisted mode.

The choice stays in effect as you move between songs and recordings in
this window. Close review before changing it. It applies to syllables
inside song review only. Song snapping and free annotation outside review
keep their usual behaviour.

**For independent comparisons**, give each annotator a separate
`--variant` containing the same song intervals and no syllable annotations.
Existing annotations in the selected variant remain visible in both modes.
Record the assigned mode separately for the study. A manual boundary in
the file alone cannot establish whether the annotator saw a proposal.

### Assisted syllable review

1. **Compare.** Translucent cyan rectangles show proposed syllables within
   the shaded song. Vertical lines mark their boundaries. The bars along
   the bottom show their timing even when syllables touch. Saved syllable
   outlines remain visible over the preview. Adjust the settings under
   **Syllable segmentation** to see a new proposal. **Discard** clears the
   proposal and resets local settings. **Use as recording defaults** is the
   only review control that changes the recording's settings.
2. **Apply.** Save the displayed intervals together with Apply or Ctrl+R. Ctrl+Z undoes the
   entire run. Each new syllable starts unlabelled, with the song's band
   and an explicit link to this song, even where another song overlaps it.
   With existing syllables you can preview alternatives, but Apply and
   repeated whole-song splits cannot replace or duplicate them.
3. **Inspect.** Use **Play song**, or choose a saved syllable and press
   Space. With the spectrogram focused, `[` and `]` step through the active
   song's syllables. Drag an edge to correct it or
   [insert a missing syllable](#inserting-a-syllable).
   Each accepted correction is saved separately.
4. **Decide.** Choose **Mark reviewed** when the saved segmentation is
   complete. One syllable needs one explicit interval. Labels can wait.
   **Exclude** records a reason and keeps the existing intervals.
   **Reopen** clears the decision so you can edit an excluded song.
5. **Move on.** Previous and next song leave the decision unchanged.
   **Close** or Ctrl+1 restores the previous view and returns to song mode. Esc dismisses a preview, then a
   selection, then song review. Temporary previews do not survive navigation.

### Inserting a syllable

During song review, drag across the missing syllable in time. The new
box starts with the active song's frequency band and analysis channel.
The vertical position of the drag does not set the band.

- In assisted review, **Shift-drag** searches for edges using the current review settings and
  the song's background reference. Adjusting the settings while the box
  is pending affects only that box. If the detector finds nothing, you
  can keep the drawn interval as a manual annotation.
- **Ctrl+Shift-drag** in either mode, or **Shift-drag** in manual review,
  places both edges by hand. This bypasses detection
  and background estimation. The selected interval expands to whole
  frames, as for other manually drawn intervals.

Inspect the result, drag an edge if needed, then press Enter to keep it
or Esc to cancel. The syllable links to the active song even where another
song overlaps it. Outside review, Shift-drag still selects both time and
frequency in the spectrogram.

### Correcting saved syllables

Right-click a saved syllable during review to see the available corrections.
A correction acts on saved intervals. If you have an unsaved box, finish or
cancel it first. Cyan comparison proposals disappear after a successful edit.

- **Adjust band…** lets you enter the lower and upper frequency limits
  in Hz. You can also drag the top or bottom edge of a selected syllable.
  **Use song band** restores the song's current limits. These edits keep
  the syllable's identity, times and last automatic estimate. They leave
  the song and other syllables unchanged.
- In assisted review, **Recalculate boundaries** (Shift+Enter) searches around the selected
  syllable within the song, using the syllable's own band, the song's
  background and the current review settings. If several detections
  overlap the old interval, the proposed interval spans their outer
  edges. The number of syllables stays the same. Press Enter to accept
  or Esc to cancel. A failed search or no overlap leaves the saved
  syllable in place. Adjust the settings to try again.
- **Split here** divides the syllable at the nearest frame to the click.
  Alternatively, point inside the syllable and press **Ctrl+K**. The two
  intervals meet at the chosen frame without snapping. Drag an edge
  afterwards if there should be a gap.
- **Merge with previous** or **Merge with next** combines two consecutive
  syllables of the active song on the same channel. You can also select
  one and press `Ctrl+[` or `Ctrl+]`. The result includes any intervening
  gap and covers both frequency bands. Overlapping syllables can be merged.
- For an **automatic split** in assisted review, discard any whole-song
  preview, select the syllable and press Ctrl+R. If the detector finds
  fewer than two events, the saved syllable stays unchanged. Use Shift+Enter
  to reconsider its boundaries as a single event.

Each split or merge creates new IDs and takes one Ctrl+Z to undo. A
previously reviewed song now needs review again. If another annotation
depends on a source syllable, resolve that link before replacing it.

Split results start unlabelled. A merge keeps a label only when the two
labels agree. Soundlab asks before replacing syllables with labels, flags,
notes or other metadata. The [source history](boundaries.md#syllable-correction-history)
keeps the original values and estimates. Review the new syllables and
assign any flags or notes that still apply.

### Background during review

In assisted review the search for syllables stays within the accepted song. The lab measures
background separately in the current band and channel using the syllable
analysis settings. The settings panel shows the source, time range and
relative level in dB.

An explicit reference stays with its song. Each preview measures it again
using the current analysis settings. The same interval can therefore give
a different level after a change of window, smoothing, band or channel.
The panel reports the duration and warns when it is shorter than two
analysis windows. This warning is a practical reminder. The calculation
requires at least one complete window and continuous audio throughout the
reference. If it cannot be used, choose another with Ctrl+3.

A song snapped using automatic margins keeps its original rough box and
margin percentage, even after manual corrections. The displayed margin
times are approximate. For older songs without an explicit reference or
a margin estimate, Soundlab first tries the nearest compatible standalone
noise annotation by midpoint. It then tries the original rough margins,
if available.

With no other reference, Soundlab samples immediately outside the song.
Each side spans the configured fraction of the song duration, with a
minimum of one analysis window, clipped to continuous audio. The panel
indicates when only one side is usable. Check for nearby calls or echoes
before relying on this fallback.

### Review decisions

**Occurrence only** means there are no linked syllable intervals.
**In progress** means at least one is saved. An explicit decision gives
**Reviewed** or **Excluded**. **Needs review** means the song, its linked
intervals or the effective sample rate changed since the decision.
Relabelling alone leaves the segmentation review intact. The status
describes a single song and says nothing about whether every song in
the recording was found.

Resolve conflicting channels and syllables extending beyond the song
before marking reviewed. Check warnings about overlap, unassigned events
and open edges. A preview needs continuous audio coverage of the search
and background windows, including the padding used in the analysis.

## How edges are found

**Song snapping** and **Syllable segmentation** start with the same
built-in values. Each has independent defaults and recording settings.
Existing settings apply to syllables. Outside review, changes to recording
settings are saved immediately in the annotations file and persist across
sessions. Ctrl+Z does not undo them. In review, changes stay local until
you explicitly save them as syllable defaults for the recording.

- **Threshold**: how far above the background a sound must rise to be found.
  Raise it in a noisy recording, so that noise is not taken for sound.
- **Shortest gap**: sounds closer together than this are one. Lower it to
  split a fast trill; raise it to keep a sound that flickers in noise whole.
- **Shortest sound**: what is shorter is not a sound, such as a click.
- **Split at dips**: split a sound where its level dips this many dB below the
  sound on both sides, even if it does not fall to the background there, as
  between the elements of a fast trill whose gaps are filled with echo. The
  parts then meet at the bottom of the dip. A gap that **Shortest gap** would
  join is split too, if it is that deep. **Off** at the lowest value.
- **Cut echo**: end a sound where it has fallen this many dB below its own
  peak, which cuts off a tail of echo. **Off** at the lowest value.
- **Advanced**: the **Window** and **Step** of the spectrum the level is
  taken from, the **Smoothing** of the level, and how much of each end of a
  box is taken for the background (**Background from**) when using margins.

**Only for this box** gives the box being made settings of its own, for a
sound unlike the rest of the recording, such as one trill that needs
splitting at dips. Changes then apply to that box alone: they are kept with
its annotation, and the recording keeps its settings. The next box has the
recording's settings again; unticking it looks in the box with them too.

The line under the settings identifies the background used. In free
syllable mode the nearest compatible noise interval takes priority over
the margins of a drawn box.

**Use defaults** clears the recording settings for the current level. **Make default** makes the settings shown the defaults,
for recordings that have none of their own; the defaults are kept between
sessions. Each annotation keeps all the settings its edges were found with,
whatever they are changed to later.

## In Python

The computational functions work without a window. Use `snap` or `split`
for edge estimates, and `snapped` or `split_into` for annotations that
record the calculation. The examples below assume a mono recording of
at least 13 seconds with a sample rate above 12 kHz.

```python
from sound import Annotation, open_sound
from soundlab import SnapSettings, boundary_info, find_again, manual, snapped, split_into

with open_sound("night.wav") as snd:
    rough = Annotation.of(snd, 12.45, 12.70, 3000, 6000, seconds=True,
                          channel=0, level="syllable", label="A")
    syllable = snapped(snd, rough)
    if syllable is not None:
        info = boundary_info(syllable)
        print(info.background.level_db, info.open_start, info.open_stop)
        again = find_again(snd, syllable)
        # Example of a human correction by one frame, retaining the estimate.
        corrected = manual(syllable, syllable.start - 1, syllable.stop)

    trill = split_into(snd, rough, SnapSettings(min_gap=0.004))
    echoed = split_into(snd, rough, SnapSettings(dip_db=6))
```

A refined event keeps its ID. Each part of a split gets its own ID.
To use a marked stretch of background instead of the margins, pass a noise
interval from the same recording as `floor_from`. Soundlab measures it in the
target band and channel.

See [Boundary provenance](boundaries.md) for the extension format and
[Finding edges](api.md#finding-edges) for the algorithm.
