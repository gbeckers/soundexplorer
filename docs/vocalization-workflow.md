# Reviewing a song in Soundlab

**Phase 3.3a · Design proposal · 14 December 2026**

This page proposes a workflow for segmenting and reviewing vocalizations.
See [Using the sound lab](lab.md) for the controls available today.
The design uses the existing audio and annotation formats and segmentation
algorithms.

## One recording, three songs

An assistant marks three song occurrences. They choose the second for
detailed work, try two segmentations, keep one, correct the boundaries and
mark the segmentation reviewed. They exclude the third song from syllable
analysis because another bird masks it.

| Song | Saved syllables | Segmentation | Reason or next action |
|---|---:|---|---|
| 1 | 0 | Occurrence only | Available for later work |
| 2 | 11 | Reviewed | Labels can be added later |
| 3 | 0 | Excluded | Overlapping bird |

All three songs remain available for studying occurrence. This table alone
cannot establish that the assistant found every intervening song. A study
of inter-song intervals also needs a record of which stretches were searched
completely for the focal bird, including any breaks in coverage.

A song reviewed as a single syllable has **one explicit child interval**.
An empty list cannot express that judgement. Excluding a song after work
has started preserves its existing children.

## Working in the browser

Add **Review song** to the Annotate menu and the context menu of a saved
song interval. Keep ordinary browsing and free annotation available.
Opening a song is a navigation action. It changes neither the file nor the
scientific selection of a focal song.

```text
Example    Song 2 of 3    Channel 1    In progress    11 saved
┌──────────────────────────────────────┬──────────────────────────┐
│ Song bar with context on both sides  │ Segmentation             │
│                                      │ Band energy              │
│ Spectrogram and saved boundaries     │ Band          3–8 kHz    │
│                                      │ Background    Margins    │
│ Preview   ━━ ━━ ━━ ━━ ━━ ━━ ━━       │ Threshold     12 dB      │
│                                      │ Minimum gap    5 ms      │
│ Play song   Play selection           │ Split at dips 18 dB      │
│                                      │ 7 proposed    Discard    │
├──────────────────────────────────────┴──────────────────────────┤
│ Previous song   Next song   Mark reviewed   Exclude…   Close   │
└─────────────────────────────────────────────────────────────────┘
```

The numbers in the sketch illustrate an interaction. They are not reference
annotations or recommended settings.

1. **Orient.** Zoom to the song with some surrounding context. Show the
   recording, variant, annotator, song position, channel, frequency range
   and review state. Dim nearby songs. Selecting a child leaves its song active.
2. **Preview.** Start with the song box and the recording's settings.
   Adjust the settings locally. Show the background source and open edges.
   Draw proposed intervals in a separate row aligned with the saved
   intervals. Show both counts, including zero and one.
3. **Apply.** For a song without saved syllables, **Apply segmentation**
   saves the displayed proposals together. The status becomes **In progress**.
   A zero-result preview offers manual insertion and leaves the file alone.
4. **Correct.** Play the song or an individual event, inspect the gaps and
   adjust the segmentation. Save each edit immediately. Flag uncertain
   events for inspection.
5. **Decide.** **Mark reviewed** records a human decision about segmentation.
   **Exclude** asks for a reason and retains the song. **Next song** moves
   on without implying either decision. A reviewer can return at any time.

When the spectrogram has focus, retain Space for playback, the bracket keys
for stepping through syllables of this song, and Ctrl+Z and Ctrl+Shift+Z for
undo and redo. Esc first dismisses a preview, then clears a selection, then
leaves song review. Keep a visible way to perform each action. Reserve
letter keys for labels.

### Trying alternatives without losing work

Changing a preview control leaves recording defaults and saved children
alone. Provide a separate **Use as recording defaults** action using the
existing settings mechanism. Discarding a preview, navigating away or
closing review drops the temporary proposal and local settings. Restore
the previous browser view on closing review in the same recording.

For the first implementation, allow comparison on a song that already has
syllables, but disable whole-song Apply. For example, show **11 saved
syllables. Edit these or undo the previous segmentation.** Offer undo
only when that action is still next in the history. Route Ctrl+R through
the same check when splitting a saved song into syllables, including
outside review. Retain the usual shortcut for splitting an individual
interval. A future replacement operation would need a policy for preserving
corrections, labels and notes.

## What belongs to the song

Use existing `sound.Annotation` objects. Songs and syllables are intervals
with levels `song` and `syllable`. Keep half-open frame bounds
`[start, stop)`, fractional frequency bounds and zero-based channel indices
on disk. Show seconds, Hz and human-readable channel numbers in the browser.

- Identify the active song by its ID within the current document and variant.
  Its position in the time-ordered list is only for navigation. Changing
  recordings or variants ends the session. If undo removes the song, leave
  review safely.
- Include only interval syllables whose `parent` equals that ID. Sort by
  start, stop and ID. Points and noise marks stay visible as context and
  do not enter the count.
- An insertion or a split made for the active song uses its ID explicitly.
  Outside review, keep the current shortest-song midpoint rule for free
  annotation. Highlight possible unassigned intervals for inspection.
  Never adopt a nearby syllable just because it overlaps the song.
- Preserve the song's ID, label, flags, note, band and time limits when
  creating children. New proposals start unlabelled and without song flags.
  A `focal` flag expresses a study choice. Any number of songs can be opened
  for review in a recording.
- Use the song's channel. For an all-channel song in a multichannel
  recording, require an explicit analysis channel before preview. Record
  that channel on each result. Do not mix channels automatically.
- Report children extending outside the song, incompatible channels,
  overlapping children and unassigned candidates. Never crop, merge,
  enlarge a song or change parentage automatically. Resolve channel or
  containment conflicts before marking reviewed. Overlap alone does not
  establish an error.

### Frequency bands

Start every proposed syllable with the song band, including the case where
the full frequency range is selected. Copy the actual bounds into each
syllable so it remains interpretable on its own. Offer **Adjust band** and
**Use song band** for a selected syllable. A later change to the parent
band leaves the children unchanged and prompts a new review.

Keep the accepted band distinct from the original search band retained in
[boundary provenance](boundaries.md). Neither dictates the frequency
range used by a future measurement. A descending series can be segmented
using a shared band and later measured under a documented analysis rule.

## Review decisions and storage

Derive the visible state from the song, its linked syllables and an
optional decision on the song. Only explicit human decisions need storage.
Evaluate the rows in order.

| Condition | Display |
|---|---|
| A stored decision no longer matches the segmentation | Needs review |
| Current decision is exclusion with a reason | Excluded |
| Current decision is review and at least one child exists | Reviewed |
| Linked syllables exist without a decision | In progress |
| No children and no decision | Occurrence only |

A preview is transient and can coexist with any state. Explicitly reopen
an excluded song before editing it. Reopening clears the decision while
retaining all intervals. A reviewed song can be corrected directly. Its
changed segmentation then needs review. Completing labels, assigning
a song type and searching a recording for occurrences are independent
tasks. None is required for segmentation review.

### Proposed extension

Store the decision on the song under `extensions.soundlab`, alongside its
optional `boundaries`. This lets the browser save and undo a decision in
the same way as other annotation edits. The example shows just that
extension for a song reviewed as one syllable.

```json
{
  "version": 1,
  "segmentation_review": {
    "decision": "reviewed",
    "reviewer": "assistant-1",
    "samplerate": 48000,
    "song": {
      "start_frame": 48000, "stop_frame": 96000,
      "low": 0.0625, "high": 0.125, "channel": 0
    },
    "syllables": [
      {
        "id": "event-17",
        "box": {
          "start_frame": 50000, "stop_frame": 93000,
          "low": 0.0625, "high": 0.125, "channel": 0
        }
      }
    ]
  }
}
```

- Each box uses the same fields as a Soundlab boundary search region. Use JSON null for unspecified bounds or channel.
  The example band is 3–6 kHz. The song ID is implicit in the containing
  annotation.
- Use `reviewed` or `excluded`. Exclusion requires a nonempty `reason`.
  Record the reviewer separately from the original annotator. Omit
  `reviewer` when no name is configured. Do not infer identity from a
  filename.
- Save the effective sample rate and the ordered IDs and accepted boxes
  of all linked syllables. Compare this snapshot on load and after edits.
  A change of membership, coordinates, channel or effective rate invalidates
  the decision even when another application made the edit. Keep the prior
  decision visible as stale until confirmed again or cleared. Undo can
  restore the matching state.
- A label, note, flag or change to future search defaults leaves the
  geometric review intact. A study may impose additional eligibility
  rules for flagged material. The snapshot cannot detect changed audio
  samples with identical layout. Retain the usual source checks.
- With no review field, an existing document opens without migration.
  Preserve unrelated metadata and extensions. An invalid or unsupported
  decision must be reported and protected against overwrite.

This small duplication makes the reviewed coordinates inspectable and
avoids relying on every editor to invalidate a status flag. It records
the latest judgement. A full edit history and a later classification
review would each need their own design.

## Implementation boundaries

**Phase 3.3b · Active song and review.** Keep state derivation and
construction of proposed annotation lists in a Qt-independent Soundlab
module. The GUI controller owns navigation, selection and temporary
settings. Reuse the existing split and background calculations, preview
drawing and `BrowserPanel.store_annotations()`. Keep study-specific rules
out of Sound Explorer and `sound`.

Invalidate pending results when the document, song, selected channel,
noise reference or settings change. Apply only the displayed result for
the current inputs. A read failure, missing audio coverage or a stale
preview must prevent Apply and identify the problem. Do not treat missing
samples as silence. Save one complete list per action. On a failed write
keep the saved state and undo history intact and allow a retry.

**Phase 3.3c · Corrections.** Provide split at a chosen position, merge
neighbouring syllables, insert, remove, adjust time or band, and recalculate
one event. Preserve identity and the last automatic estimate for a manual
correction of the same event. One-to-many and many-to-one edits create
new identities. Before implementing those operations, agree how to retain
lineage and resolve conflicting metadata or dependent annotations. Never
invent an automatic estimate for a manually constructed interval.

### Acceptance checks for implementation

| Exercise | Expected result |
|---|---|
| Activate the longer of two overlapping songs | New children link to that song even if the other is shorter |
| Preview zero, one and several events | The counts and overlays agree, and the file stays unchanged |
| Apply twice or use Ctrl+R again | One set of children, one undo step for its creation |
| Change settings, then navigate or undo during preview | No stale result can be applied and saved defaults survive |
| Review one child, relabel it, move it and undo | Reviewed, still reviewed, needs review, reviewed |
| Remove the final child in another editor and reopen | The old review is stale |
| Exclude with a reason and reopen the saved file | The reason and any children survive |
| Change one child's band | Siblings and the song retain their bounds |
| Switch variant, change source or encounter a failed save | No cross-document edits or false indication of success |

## Decisions for the pilot

The project should decide how to select songs, what to do with continuous
singing, how to treat echo and overlapping individuals, and what counts
as one syllable. In particular, a dip in energy can suggest a boundary
without establishing a silent interval. Keep the detector's minimum gap
separate from any biological definition.

Compare independent manual annotations with assisted work on a subset.
Include rapid sweeps, graded pitch series, weak signals and interference.
Record missed events, extra splits, merged events, onset and offset
differences, and time spent correcting each song. Use independent variants
and retain the exact audio source for each comparison. Evaluate agreement
on which units exist separately from agreement on their labels.

The pilot can also test whether occurrence marking is feasible across
entire recordings. Defer a search-coverage format, classification scheme,
gallery, new detectors and automatic recognition until those needs are
clearer.
