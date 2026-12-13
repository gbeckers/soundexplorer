# Using the sound lab

Soundlab finds the edges of a sound in a rough selection and splits a run
of sounds into individual events. The [Python functions](#in-python) work
in scripts and notebooks without a desktop environment.

The optional [desktop application](installing.md) adds an **annotation mode**
to the [explorer](explorer.md) and its [browser](browser.md). It uses the
same analysis functions and lets you review the results as you work.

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
song, choose **Annotate ▸ Annotation mode** (Ctrl+M). Then:

1. **Draw a rough box** around a sound with Shift and drag, in the
   spectrogram of the channel where it is clearest. Leave a little room
   before and after it. The lab finds where the sound starts and stops in
   that band and channel: the box you drew stays dotted, and the selection
   shows the edges found. The status line says if the box cut the sound off.
2. **Give it a label** by typing a letter or digit, and **flags** with Shift
   and a letter (see below).
3. **Keep it** with Enter. If the edges found are wrong, drag them first;
   the annotation then says its edges were placed by hand.

Tab keeps the box and places a box of the same size, band and channel right
after it, for the next sound. Move it over the sound, or press Enter to look
in it as it is, and Enter again to keep it. A run of like sounds, such as the
elements of a trill, needs one box: Ctrl+R splits it into each of them.
Where it would split is shown before you press it, in cyan, whenever it would
make more than one, and the status line says how many ("Ctrl+R would make
6"); so too for a song chosen while syllables are marked. Ctrl+Shift+R (or
**Annotate ▸ Preview split**) turns this off and on.

How edges are found can be changed for each recording, and for a single box,
in the **Annotation** section of the [settings](#how-edges-are-found): a
higher threshold for a noisy recording, splitting at dips for one fast
trill. A box being made is looked in again at once when one is changed, so
that you see what it does, and where Ctrl+R would split it moves with them. When the background is taken from noise you
marked, the status line says which.

Choose a **level** with Ctrl+1 for songs, Ctrl+2 for syllables or Ctrl+3
for noise. When you accept a syllable, the lab links it to the shortest song
that contains its midpoint on the same channel or on all channels. If no
song qualifies, the lab saves the syllable without a parent and tells you.

To divide an existing song into syllables, choose the song, press Ctrl+2
and check the preview before pressing Ctrl+R. The song stays in the file.
Splitting at the same level replaces the original interval. You cannot
replace a song with parts or delete it while syllables still refer to it.

Noise intervals stay as drawn. Point annotations can be selected and
labelled. Only intervals can be searched, split or used as background.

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
| Shift + drag | A rough box, looked in at once |
| Enter | Keep the box (a box placed with Tab: look in it first) |
| Shift + Enter | Look again in the annotation chosen, with the settings as they are now |
| Tab | Keep it, and place the next |
| Esc | Let go of the box or the annotation chosen |
| A letter or digit | The label of the box, or of the annotation chosen, and of those that follow |
| Shift + O, B, L, S, G, Z | Flags: overlapped, uncertain-boundary, uncertain-label, shifted, graded, buzz |
| Shift + T, I, W, C, N, F | Flags: uncertain-type, incomplete, other-bird?, continuous, window, focal |
| Ctrl + 1, 2, 3 | Mark songs, syllables, noise |
| Ctrl + R | Split the box into each sound in it |
| Ctrl + Shift + R | Show where Ctrl+R would split, or stop showing it |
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

## How edges are found

The **Annotation** section of the settings panel sets how the edges of a sound are found in a box
drawn in [annotation mode](#annotation-mode), and how Ctrl+R splits a run.
Every recording has its own noise and background, so these settings are the
recording's: changed here, they are kept in its annotations file at once,
and the recording is opened with them the next time. Changing them is not
undone with Ctrl+Z. A recording without settings of its own uses the
defaults; the line at the top of the section says which are in use.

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
  box is taken for the background (**Background from**), unless noise has
  been marked: then the nearest noise marked is.

**Only for this box** gives the box being made settings of its own, for a
sound unlike the rest of the recording, such as one trill that needs
splitting at dips. Changes then apply to that box alone: they are kept with
its annotation, and the recording keeps its settings. The next box has the
recording's settings again; unticking it looks in the box with them too.

The line under the settings says what the **background** of the box being
made was taken from: the nearest stretch marked as noise, in the box's band
and channel, or else the margins of the box. Mark a stretch of noise where
sounds follow each other too closely to leave the margins quiet.

**Use defaults** lets the recording go back to the defaults, and keeps no
settings in its file. **Make default** makes the settings shown the defaults,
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
