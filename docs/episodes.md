# Analysis episodes

An episode keeps a target interval together with the surrounding audio
available to an algorithm. For example, a filter may need samples before
and after a bird call, while a duration measurement concerns only the call.

Episodes require the development version of `sound` with `Sound.slice_frames()`
and `Sound.materialize()`. With the two repositories side by side, run
`python -m pip install -e ../sound -e ./soundlab` from the Sound Explorer
checkout. The existing annotation tools also work with the 0.2.0 release.

## Choose a target

All positions and margins are integer frames. The start is included and
the stop is excluded. The target must contain at least one frame.

```python
import numpy as np
from sound import ArraySound
from soundlab import Episode

fs = 48_000
t = np.arange(fs) / fs
recording = ArraySound(np.sin(2 * np.pi * 1000 * t), samplerate=fs)
episode = Episode.from_recording(recording, 240, 5040, margin=(480, 960))

assert episode.left_margin == 240
assert episode.right_margin == 960
assert episode.nframes == 4800
assert episode.duration == 0.1
assert episode.target.read_frames().shape == (4800, 1)
assert episode.sound.read_frames().shape == (6000, 1)
```

The recording starts only 240 frames before the target, so the left margin
is shorter than requested. A single value such as `margin=480` requests the
same number of frames on both sides. Only margins may be clipped. When the
input is a slice, both the target and the margins stay within that slice.

Use `Episode(recording)` for the whole recording. If the audio already
includes the desired margins, `Episode(recording, start, stop)` keeps all
of it as context. In contrast, `from_recording` borrows just the requested
excerpt. None of these constructors reads samples.

## Work with annotations

```python
from sound import Annotation, open_sound
from soundlab import Episode

with open_sound("night.sound.yaml") as recording:
    call = Annotation.of(recording, 12000, 18000, channel=0)
    episode = Episode.from_annotation(recording, call, margin=480)
    memory = episode.materialize()

assert memory.origin.start_frame == 11520
assert (memory.start, memory.stop) == (480, 6480)
assert (memory.source_start, memory.source_stop) == (12000, 18000)
```

The annotation interval must be relative to the supplied sound. Check the
association of a saved annotation document with its recording before using
individual annotations. An episode uses the time bounds alone. It retains
all channels in their original order and applies no band filtering, even
when the annotation identifies one channel or a frequency band. A point
has no duration. Choose explicit target bounds around it instead.

## Keep the right coordinates

A borrowed episode needs its source to stay open. Calling
`episode.materialize()` copies the target and both actual margins and keeps
the original coordinate record. Calling `episode.sound.materialize()` alone
returns the audio without that record. For large recordings, extract the
excerpt before copying.

For frame `i` of `episode.sound`, use the following conversions.

| Quantity | Expression |
|---|---|
| Original frame | `episode.origin.start_frame + i` |
| Time in seconds on the file clock | `(episode.origin.start_frame + i) / episode.origin.file_samplerate` |
| Physical seconds from the target start | `(i - episode.start) / episode.samplerate` |

For example, a sidecar may correct a nominal 48000 Hz rate to 47998.7 Hz.
A target spanning 48000 frames occupies one second on the file clock. Its
physical duration is `48000 / 47998.7` seconds. Use integer frame offsets
for exact alignment, since wall-clock timestamps have microsecond precision.

The origin refers to the original logical recording, even through nested
slices. Its path may identify a sidecar, may be relative as originally
supplied, or may be absent for generated audio. It provides coordinates
without retaining a reader or verifying that a file has stayed unchanged.

## Check for missing audio

Use `episode.target_complete` when only the target enters a measurement.
Use `episode.complete` when the entire supplied context is required.
A gap in a margin can leave the target complete. Numeric gap fills never
restore coverage. Scheduled silence in a playback sequence is covered.

Completeness describes the audio actually present in the episode. If a
method requires a minimum number of surrounding frames, check
`left_margin` and `right_margin` separately. The episode itself neither
pads short margins nor decides whether a particular measurement is valid.

## Analyse an episode

Use `Analysis` to share samples across calculations. Continuing with the
sine wave in [Choose a target](#choose-a-target), request the wider interval
first if you need both arrays.

```python
from soundlab import Analysis

analysis = Analysis(episode)
context = analysis.waveform_with_margins
target = analysis.waveform

assert context.shape == (6000, 1)
assert target.shape == (4800, 1)
assert np.shares_memory(target, context)
assert target is analysis.waveform
```

Construction reads no samples. Asking for the target first reads only
that interval. A later request for context then reads the entire episode
separately. Without margins both properties return the same array.
`Analysis(recording)` uses the entire recording as its target, so select
an episode first for long recordings.

Both arrays contain **uncalibrated float64 amplitudes** in the original
channel order. For integer PCM with `bits` meaningful bits, the amplitude
is `(code - zero) / 2**(bits - 1)`, where `zero` is 128 for unsigned PCM8
and 0 otherwise. Floating samples retain their values, including values
outside ±1, infinities and NaNs. Converting to float64 cannot recover
precision already lost during decoding. No mean subtraction, filtering
or level adjustment is applied.

Each request checks coverage over its own interval. Missing frames raise
`ValueError` even with a numeric gap fill. A gap confined to a margin
therefore allows `waveform` but prevents `waveform_with_margins`.
Scheduled silence counts as audio. Coverage alone makes no guarantee
about finite values or signal quality.

Treat cached arrays as read-only. Use `target.copy()` for editing.
`analysis.clear_cache()` releases the analysis's references to results.
Arrays held by the caller remain usable. A failed computation can be
retried and leaves earlier results in place. Keep borrowed sources open
and unchanged, or use `Analysis(episode.materialize())` before closing them.

Each analysis has its own cache and immutable `AnalysisSettings`.
Waveforms have no adjustable settings. Calling
`analysis.with_settings(settings)` creates a fresh analysis of the same
episode. Use a separate analysis per worker.
