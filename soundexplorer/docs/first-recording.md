# From a memory card to a recording

A recorder on the Dante trail in Costa Rica ran for just over thirteen
hours. It split the night across six stereo files and wrote the same
incorrect start time into each one. The field notes give the actual start.
We'll use that information to make one continuous timeline, then mark a
call and save a short excerpt.

Follow along with your own recordings in a writable folder. The rainforest
files are pictured here and are not included with the program. If you have
one file and just want to listen, go straight from step 1 to step 5.

## 1. Open a folder

After [installation](installing.md), run `sound-explorer`. Choose
**File ▸ Open folder…** or drop a folder on the window. Select an audio
file on the left. The **Browser** tab shows the sound. Click in the
picture and press Space to listen, then click Stop.

## 2. Check the recorder clock

Choose **View ▸ Show recording details** and look at **Duration**,
**Channels** and **Start** in the file list.
Select the first file and open **Info** to see where its start time came
from. Compare the next file with your notes.

In this example, the first five files each last about two hours and
fifteen minutes. The shorter sixth file ends the night. All six report
the same start. The recorder's clock alone cannot tell us their order.

## 3. Put the files in order

Select the first audio file, then Shift-click the last. Leave any existing
`.sound.yaml` files out of the selection. Open the **Sidecar** tab.
The draft describes how to read the files together. No audio is copied.

For this night we know the recorder ran continuously and numbered the
files in order, from `LS_50249.WAV` to `LS_50254.WAV`.

1. Look for rows labelled **files stacked**. Matching times and lengths
   can make consecutive files look like simultaneous microphones. Select
   each incorrectly stacked row and choose **Unstack**.
2. Choose **Sort by name** and check the order. Under **Segments follow**
   choose **One directly after the other**. Leave individual **Start**
   and **Offset (frames)** cells empty.
3. Check that you have six segments and two channels. If you recorded
   a separate file for each microphone or paused between takes, use
   [the arrangement guide](explorer.md#making-one-recording-of-several-files)
   to choose the appropriate layout for your files.

## 4. Correct the start and save the description

Open **Overrides**. In **Time of frame zero** enter the local time of
the first sample. For this recording it was `2013-09-02T16:47:13`.
Set **Time zone** to `America/Costa_Rica`. Use the date, time and zone
from your own notes for your recording.

Check the summary at the bottom. For this night it shows six segments,
13:02:51.275, two channels and 44,100 Hz. **Sidecar ▸ Inspect unsaved result**
lets you check the combined recording before saving.

Choose **Sidecar ▸ Save** and give the description a new name, such as
`night.sound.yaml`. The explorer selects the saved sidecar. Open **Browser**
and press Home to see the whole recording.

![The six files described by a single sidecar, with the time axis crossing midnight](images/explorer-overview.png)

*The selected sidecar uses the recorder's file numbers in its name.
The scale bar spans two hours. The view covers thirteen hours.*

## 5. Find and mark a call

Keep the sidecar selected if you want your marks on the combined timeline.
Point at a sound and scroll up to zoom in. Drag left or right to move
through time. If the status line says the view is sampled, short calls
can be missing. Zoom in or switch [Overview](overview.md) to **Complete**.

Hold Shift and drag a box around a call in the spectrogram. Press Space
to play the selection. Drag the edges to adjust it. To select the same
time across all frequencies, Shift-drag in the waveform above instead.

![A rectangle around several high-frequency calls, with timing and frequency labels](images/browser-selection.png)

*This close-up uses a different rainforest recording. The box selects
calls between 9.5 and 15.5 kHz.*

Choose **File ▸ Annotate selection…**, enter a label such as `call` and
confirm. Press Escape to clear the selection. The marker remains. To
hear it again, right-click the marker, choose **Select “call”** and
press Space. Reopen the same sidecar next time to see your marks.

## 6. Save a short excerpt

With the interval selected, choose **File ▸ Save selection as…**.
Pick a new name such as `morning-call.wav`. Check the proposed WAVE
and sidecar names before confirming. Replacing an export can also
replace or remove its companion sidecar.

The excerpt contains the selected time across **all channels and all
frequencies**, even if you listened to one channel or a filtered band.
Open the excerpt to check it. Keep the original recording and its
[description and annotations](files.md) for future edits.
