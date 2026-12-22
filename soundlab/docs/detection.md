# Find a call or split a trill

Start with a rough interval, a channel and a frequency band. Soundlab
looks for rises in band level relative to the background. You can ask
for the outer boundaries of the whole event or for its individual parts.

| Question | Return frame estimates | Return annotations with provenance |
|---|---|---|
| Where does the whole event begin and end? | `snap` | `snapped` |
| Where are the separate parts? | `split` | `split_into` |

The first pair returns `None` if nothing is found. The second pair
returns an empty list. None of these functions writes a file.

For detection across a recording, Notelab offers a separate
[band energy detector](https://github.com/gbeckers/notelab/blob/main/docs/detection.md).
Its level, background and boundary rules differ from Soundlab's. Evaluate
the settings on representative recordings before comparing detections.

## Make a rough selection

Try two 40 ms tone bursts separated by 20 ms of background noise.
The example uses a fixed random seed so that you can repeat the search.

```python
import numpy as np
from sound import Annotation, ArraySound
from soundlab import SnapSettings, snap, split

fs = 48_000
t = np.arange(9600) / fs
samples = np.random.default_rng(42).normal(0, 0.001, len(t))
for start in (2400, 5280):
    part = slice(start, start + 1920)
    samples[part] += 0.3 * np.sin(2 * np.pi * 3000 * t[part])
recording = ArraySound(samples, samplerate=fs)
box = Annotation.of(recording, 0.02, 0.18, 2000, 4000, seconds=True, channel=0)
```

With your own recording, use `open_sound` and keep the recording open
during the search. Choose a channel explicitly for multichannel audio.
Leave room for background at each end. `Annotation.of` accepts seconds
with `seconds=True` and frequency limits in Hz.

## Compare one event with two parts

```python
whole = snap(recording, box)
parts = split(recording, box)
assert whole is not None and len(parts) == 2
assert whole.start == parts[0].start
assert whole.stop == parts[-1].stop
for part in parts:
    print(part.start / fs, part.stop / fs, part.open_start, part.open_stop)
```

The tones occupy 0.050–0.090 s and 0.110–0.150 s. Compare the estimates
with these times. Windows straddling a boundary contain sound on only
one side, so estimates can extend into the background. An open boundary
means that the level was already above threshold at the edge of the
analysed grid. Try a wider box before interpreting that duration.

```python
joined = split(recording, box, SnapSettings(min_gap=0.030))
assert len(joined) == 1
```

Changing the minimum gap to 30 ms joins the two bursts. The comparison
uses the gap between estimated crossings. A 20 ms gap in the input
need not produce a 20 ms gap between crossings.

## Use a separate background interval

If a neighbouring call fills a margin, choose background from another
part of the same recording. The example measures the first 30 ms in
the target band and channel.

```python
from soundlab import boundary_info, find_again, manual, snapped, split_into

noise = Annotation.of(recording, 0, 0.030, seconds=True, channel=0)
event = snapped(recording, box, floor_from=noise)
syllables = split_into(recording, box, floor_from=noise)
assert event is not None and event.id == box.id
assert len(syllables) == 2
info = boundary_info(syllables[0])
print(info.background.level_db, info.open_start, info.open_stop)
```

`snapped` keeps the original ID. Each part from `split_into` receives a
new ID and inherits the box's metadata. A split alone does not establish
a song–syllable hierarchy. For a fixed numerical background use `floor_db`
instead of a noise annotation.

## Review and repeat an estimate

```python
first = syllables[0]
corrected = manual(first, first.start + 1, first.stop)
replayed = find_again(recording, corrected)
assert (replayed.start, replayed.stop) == (first.start, first.stop)
```

The one-frame change illustrates a manual edit. Replay uses the original
search and saved numerical background. It leaves the correction intact.
See [how segmentation works](segmentation.md), [boundary provenance](boundaries.md)
and [interactive review](lab.md#reviewing-a-song). Once you accept an
interval, use `Episode.from_annotation` to [measure it](annotations.md).
