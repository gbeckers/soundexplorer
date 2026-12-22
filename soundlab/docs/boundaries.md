# Soundlab boundary provenance

**Extension version 1.** Soundlab uses `extensions.soundlab` in the
[sound annotation format](https://github.com/gbeckers/sound/blob/main/docs/annotation-format.md).
The annotation gives the accepted interval. The extension records how its
boundaries were chosen. Without `boundaries`, their origin is unknown.

## Two places for settings

The document's `extensions.soundlab` object has an integer `version` of 1
and two optional objects for future searches. Existing `snap_settings`
apply to syllables and `song_snap_settings` apply to songs.
Use `snap_settings(document)` to read the syllable defaults and
`with_snap_settings(document, settings)` to return an updated document.
Pass `level="song"` to either function for song settings.
Passing `None` clears only the selected level's defaults.

Each interval's `extensions.soundlab` object also has integer `version` 1.
Its optional `boundaries` object describes a single result. Automatic
results store their own complete settings, even when they match the defaults.
Changing defaults leaves those results alone. Other named extensions and
other fields in the Soundlab object survive updates.

## Automatic boundaries

For example, the following is the value of `extensions.soundlab` on an
interval whose boundaries were estimated from the margins of a selection.
The numbers illustrate the format.

```json
{
  "version": 1,
  "boundaries": {
    "method": "snap",
    "method_version": 1,
    "samplerate": 48000,
    "rough": {
      "start_frame": 483840,
      "stop_frame": 490560,
      "low": 0.0625,
      "high": 0.125,
      "channel": 0
    },
    "settings": {
      "threshold_db": 12.0,
      "min_gap": 0.005,
      "min_duration": 0.003,
      "smooth": 0.001,
      "window": 128,
      "hop": 16,
      "margin": 0.1,
      "decay_db": null,
      "dip_db": null
    },
    "background": {"method": "margins", "level_db": -58.3},
    "open_start": false,
    "open_stop": false
  }
}
```

All fields shown inside `boundaries` are required for an automatic result.

| Field | Meaning |
| --- | --- |
| `method` | `snap` takes the outer edges of the events found in the box. `split` returns a separate interval for each event. |
| `method_version` | Integer 1 identifies the calculation described in [How segmentation works](segmentation.md). It is independent of the extension version and package release. |
| `samplerate` | Positive effective rate in Hz used for time-dependent calculations. |
| `rough` | Original search box. The accepted automatic result lies within it. |
| `settings` | Complete `SnapSettings.as_dict()` output. |
| `background` | Origin and numerical level used as the detection floor. |
| `open_start`, `open_stop` | Booleans indicating that the event was already present at the start of the box or still present at its end. Check such intervals before measuring duration. |

A box stores all five coordinates. Frame indices are integers starting at
zero and describe the half-open interval `[start_frame, stop_frame)`.
Both frequency bounds are null for the full band. Otherwise they are
fractions of the effective sample rate with `0 <= low < high <= 0.5`.
The channel index starts at zero. A null channel is allowed for a search
on a mono recording. Point annotations cannot define a search or noise box.

The settings `window` and `hop` are in frames. `smooth`, `min_gap` and
`min_duration` are in seconds. `margin` is the fraction of the box at
each end. `threshold_db`, `decay_db` and `dip_db` are in decibels.
Use null to disable decay or dip splitting. All numeric values must be finite.

## Song reference

A song interval may have an optional `extensions.soundlab.background_reference`
object. Its two integer fields define a half-open interval of frames on the
same source timeline as the song. For example, the following extension
records a reference starting at frame 420000 and ending before frame 432000.

```json
{
  "version": 1,
  "background_reference": {"start_frame": 420000, "stop_frame": 432000}
}
```

The start must be nonnegative and strictly less than the stop. The interval
must be disjoint from the accepted song. It inherits the current analysis
band and channel. It has no separate annotation ID. Changing this interval
affects future searches. The historical measurements in `boundaries` stay
with their respective estimates, including after manual corrections.

## Background

The saved `level_db` is a relative band level from Soundlab's
`band_level` calculation. It does not represent calibrated sound pressure.

- `reference` stores the reference region's five box coordinates and
  `level_db`. The first window starts at the first reference frame.
  Advance by `hop` frames, keeping only windows entirely within the interval.
  The estimate is the median of the resulting smoothed band levels in dB.
  This method requires continuous coverage and at least one full window.
- `margins` uses the median level of the two margins taken together.
- `song_margins` stores the five box coordinates of the original song search
  in the current analysis band and channel, plus the saved song `margin`
  fraction. The syllable search box remains the accepted song. For each
  end of the original box take the first or last `ceil(margin * n)` of
  its `n` level columns, then take the median of the combined values.
- `outside` stores an `outside` array of one or two boxes adjacent to the
  song. Compute levels separately for each box using only complete windows
  within it. Take the median of the pooled columns. See
  [background during review](lab.md#background-during-review) for selection rules.
  Older Soundlab versions may reject unfamiliar background methods.
- `fixed` uses the supplied `floor_db`. A string supplied as `floor_from`
  is retained as an optional `annotation_id` reference. A reference alone
  cannot establish which samples were used.
- `annotation` measures the median level in the noise interval supplied
  as `floor_from`, using the target band's limits and channel. Supply the
  interval without a separate `floor_db`. This form requires the ID and all
  five box coordinates, as in this example.

```json
{
  "method": "annotation",
  "level_db": -61.7,
  "annotation_id": "noise-003",
  "start_frame": 420000,
  "stop_frame": 432000,
  "low": 0.0625,
  "high": 0.125,
  "channel": 0
}
```

The noise ID is a historical reference. Moving or deleting that annotation
does not change the stored region or level. The region lets you remeasure
the background if the original samples remain available.

## Manual boundaries and replay

Use `manual(annotation, start, stop)` to place boundaries by hand. This
preserves the ID. A purely manual interval stores `{"method": "manual"}`
as its boundaries. A corrected automatic interval also stores `previous`,
the complete automatic boundaries object with one extra field, `result`.
This box captures the automatic result before correction. Repeated manual
edits retain just that last automatic result. Using a generic coordinate
edit bypasses this history.

`find_again(sound, annotation)` repeats the automatic calculation using the
saved rough box, settings and numerical background. It retains events that
overlap the original automatic interval, even if a subsequent manual edit
moved the accepted interval elsewhere. It returns the outer edges of those
events or `None` if there is no overlap. It never changes the annotation.

Load the document with `read_annotation_file(path, sound=snd)` to check
source compatibility first. Layout checks do not verify sample contents.
Replay needs the same signal, channel arrangement and effective rate.
A changed rate, unsupported version, invalid record or missing automatic
estimate raises `ValueError`. To calculate at a new rate, deliberately
make a fresh search with `snap` or `split` on the intended region.

## Syllable correction history

Splitting a saved syllable or merging two saved syllables in the desktop
application gives each result a new ID, the same parent and channel, and
the current annotator. Each result stores an optional `derivation` object
under `extensions.soundlab`. Manual splits and merges have manual boundaries.
An automatic split records each new estimate in its own `boundaries`.

| Field | Meaning |
|---|---|
| `operation` | `split` or `merge` |
| `sources` | One source ID for a split or two in temporal order for a merge |
| `history` | Source and ancestor records keyed by their original IDs |

Each record has a `box` with the five accepted coordinates, plus `level`,
`parent`, `label`, `flags`, `note`, `annotator`, `usermetadata` and `extensions`.
The original boundary estimate, if present, is in the recorded extensions.
For a previously derived source, its `operation` and `sources` refer to the
same flat history. This stores a shared ancestor once within each result.

For example, to inspect the immediate sources of a corrected syllable
read from an annotation file, use the following loop.

```python
origin = syllable.extensions.get("soundlab", {}).get("derivation")
if origin:
    for source_id in origin["sources"]:
        source = origin["history"][source_id]
        print(origin["operation"], source_id, source["box"], source["label"])
```

These IDs identify historical records. They need no corresponding live
annotation. The history describes splits and merges only. It cannot
reconstruct deleted annotations or every intermediate boundary adjustment.

## Segmentation review

When a reviewer marks a song reviewed or excluded, the song's
`extensions.soundlab.segmentation_review` stores a snapshot of the
accepted segmentation. Only syllable intervals whose `parent` is the
song's ID belong to that song. Overlap alone does not establish membership.

| Field | Saved value |
|---|---|
| `decision` | `reviewed` or `excluded` |
| `reason` | Required for an exclusion and absent for a review |
| `reviewer` | Optional reviewer name |
| `samplerate` | Effective sample rate in Hz |
| `song` | The song's accepted box with frame bounds, band and channel |
| `syllables` | Ordered list of objects with the syllable `id` and accepted `box` |

The [desktop review](lab.md#review-decisions) compares the saved rate,
song box and linked syllable IDs and boxes with the current values.
A difference gives **Needs review**. Changes to labels, flags and search
settings alone leave the decision current. Reopening removes the decision
and leaves the syllables in place. A review concerns one song's segmentation.
It makes no claim about the completeness of detection across the recording.
