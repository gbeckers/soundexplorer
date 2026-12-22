# Measure annotated calls

You have marked several calls in a recording. Now you want a row for each
call and microphone giving the mean peak frequency, with enough information
to find the original interval again. This example reads the recording and
its annotations without changing either file.

## Start with a recording

In [Sound Explorer](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/annotations.md),
select a call, choose **File ▸ Annotate selection…** and label it `call`.
Repeat for other calls. Use the same source in Python that you opened
in the browser. The default documents for `night.wav` and `night.sound.yaml`
are `night.wav.annot.json` and `night.sound.yaml.annot.json` respectively.

If you have your own files, skip to [Measure the intervals](#measure-the-intervals)
and set `path` to your audio file or sidecar. Otherwise run this example
to make a temporary stereo recording and an annotation document. Keep
`folder` alive until you finish.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sound import Annotation, AnnotationFile, ArraySound, annotations_path, open_sound

folder = TemporaryDirectory()
path = Path(folder.name) / "night.wav"
fs = 48_000
t = np.arange(9600) / fs
left = 0.2 * np.sin(2 * np.pi * 3000 * t)
right = 0.2 * np.sin(2 * np.pi * 4500 * t)
ArraySound(np.column_stack([left, right]), samplerate=fs).write(path)

with open_sound(path) as recording:
    calls = [
        Annotation.of(recording, 0, 4800, label="call"),
        Annotation.of(recording, 4800, 9600, 2000, 4000, channel=0, label="call"),
    ]
    AnnotationFile.from_sound(recording, calls).write(annotations_path(path))
```

The first annotation covers both channels. The second specifies channel
zero and a band of 2000–4000 Hz. `Annotation.of` takes frequency limits in
Hz and stores them as fractions of the effective sample rate.

## Measure the intervals

For this example, measure every interval labelled `call`. Honour an
explicit channel and band. For an unspecified channel report one row per
channel. For an unspecified band search the full spectrum. These are
analysis choices. `Episode.from_annotation` selects **only the time interval**.

```python
from sound import annotations_path, open_sound, read_annotation_file
from soundlab import Analysis, Episode
from soundlab.features import contour_statistics

# For your own data set path here, for example path = "night.sound.yaml".
rows = []
with open_sound(path) as recording:
    document = read_annotation_file(annotations_path(path), sound=recording)
    if document.compare_source(recording).status != "match":
        raise ValueError("Check the annotation source before measuring")

    for item in document.annotations:
        if item.label != "call" or item.is_point:
            continue
        episode = Episode.from_annotation(recording, item)
        if not episode.target_complete:
            raise ValueError(f"Missing audio in {item.id}")
        analysis = Analysis(episode)
        rate = episode.samplerate
        low = 0.0 if item.low is None else item.low * rate
        high = rate / 2 if item.high is None else item.high * rate
        peak = analysis.get_peak_frequency(low=low, high=high)
        stats = contour_statistics(peak.times, peak.values, duration=episode.duration)
        channels = range(recording.nchannels) if item.channel is None else [item.channel]
        for channel in channels:
            rows.append({
                "source": str(path),
                "id": item.id,
                "channel": channel,
                "start_frame": item.start,
                "stop_frame": item.stop,
                "low_hz": low,
                "high_hz": high,
                "grid": analysis.spectrogram.grid,
                "mean_peak_hz": stats.mean[channel],
            })

for row in rows:
    print(row["id"], row["channel"], row["mean_peak_hz"])
```

For the temporary recording, expect three rows. The first ID occurs
twice, with means of 3000 Hz and 4500 Hz on channels 0 and 1. The second
occurs once, with 3000 Hz on channel 0. The IDs are generated when you
create the annotations.

## Before measuring your data

- **Check the source.** The example deliberately requires an exact source
  and layout match. A match does not verify sample contents. For renamed
  files, compatible layouts and unbound documents, see
  [checking the source](https://github.com/gbeckers/sound/blob/main/docs/library.md#checking-the-source-of-annotations).
  For a named variant use, for example, `annotations_path(path, "joan")`.
- **Check the intervals.** A point has no duration. A gap prevents analysis
  even with numeric fill. The example stops on a gap, a target shorter
  than one window, or a band containing no bin centres. Decide how to
  account for exclusions before comparing groups.
- **Check the estimates.** A silent band yields NaN. The mean uses observed
  peaks and is NaN if all are missing. Weak noise can still supply a peak.
  A peak can follow a harmonic or another species.
- **Preserve the context.** Keep the source and annotation document,
  package versions, settings, resolved grid and inclusion rules with the
  results. If you need the audio after closing the recording,
  [materialize the episode](episodes.md#keep-the-right-coordinates) first.

## Use the same intervals in Notelab

For a study involving many recordings, [import the annotation document
into a Notelab note set](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#importing-annotation-files-from-sound).
The example above produces **three measurement rows** in Python. Importing
the same two intervals creates **two notes** in Notelab. Each note has a
new ID. The import provenance maps that ID to the original annotation ID.

Before comparing results, check the following choices.

- **Channels and bands.** The Python loop explicitly selects a channel
  and limits the peak search when the annotation specifies them. Notelab
  retains these fields for reference and measures all channels. The
  annotated band does not constrain its peak search.
- **Levels.** Notelab imports intervals from all levels and skips points.
  A song and its syllables can therefore produce overlapping notes.
  Select the `syllable` tier if only syllables belong in your study.
- **Clocks.** Notelab stores note positions in seconds on the file clock.
  Multiply by the file rate and round to recover frame indices. Use the
  effective rate for physical durations and frequencies. See
  [episode coordinates](episodes.md#keep-the-right-coordinates).

Keep the source document for parent links, flags and [review decisions](boundaries.md#segmentation-review).
If you edit the annotations, import a new note set to capture the changes.
