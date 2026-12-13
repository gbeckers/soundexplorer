# Soundlab boundary provenance

**Extension version 1.** Soundlab uses `extensions.soundlab` in the
[sound annotation format](https://github.com/gbeckers/sound/blob/main/docs/annotation-format.md).
The annotation gives the accepted interval. The extension records how its
boundaries were chosen. Without `boundaries`, their origin is unknown.

## Two places for settings

The document's `extensions.soundlab` object has an integer `version` of 1
and an optional `snap_settings` object. These are defaults for future
searches. Use `snap_settings(document)` to read them and
`with_snap_settings(document, settings)` to return an updated document.
Passing `None` clears the defaults.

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
| `method_version` | Integer 1 identifies the calculation described in [Finding edges](api.md#finding-edges). It is independent of the extension version and package release. |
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

## Background

The saved `level_db` is a relative band level from Soundlab's
`band_level` calculation. It does not represent calibrated sound pressure.

- `margins` uses the median level of the two margins taken together.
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
