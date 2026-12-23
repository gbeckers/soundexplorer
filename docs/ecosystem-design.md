# Design of the sound ecosystem

A recording may pass through several applications before it contributes
a row to a results table. This guide is for people developing those
applications. It explains where decisions belong, what has to survive a
change of application and which results can be compared.

- [Package responsibilities](#package-responsibilities)
- [Dependencies and installations](#dependencies-and-installations)
- [Recording identity and coordinates](#recording-identity-and-coordinates)
- [From a marked call to a measurement](#from-a-marked-call-to-a-measurement)
- [Scientific representations and algorithms](#scientific-representations-and-algorithms)
- [Browsing long recordings](#browsing-long-recordings)
- [Where to add a feature](#where-to-add-a-feature)
- [Changing a shared implementation](#changing-a-shared-implementation)

The linked package manuals define the file formats, APIs and measurement
methods. Update this guide when a change affects how packages work together.
Keep method parameters, version requirements and release plans with the
package that owns them.

## Package responsibilities

| Package | Question | Responsibility |
|---|---|---|
| [sound](https://github.com/gbeckers/sound/blob/main/docs/design.md) | What samples and descriptions belong to this sound? | Recordings, playback sequences, sample access, clocks, coverage, calibration, sidecars and annotation interchange |
| [Sound Explorer](../soundexplorer/docs/index.md) | How can I inspect and describe the recording? | Browsing, visualization, playback, metadata editing, manual annotation, export and reusable desktop components |
| [Soundlab](../soundlab/docs/index.md) | What can I find and measure in the signal? | Scientific representations, acoustic features, event boundaries, segmentation and optional desktop tools for specialist annotation |
| [Notelab](https://github.com/gbeckers/notelab/blob/main/docs/README.md) | How can I measure many events consistently across a study? | Recording inventories, note sets, configured measurements, comparisons, galleries, batch processing, provenance and result tables |

A useful way to decide who owns an operation is to ask what knowledge
it requires. Reading a calibrated sample requires knowledge of the source.
Drawing a selection requires knowledge of the view. Estimating the onset of
a call requires a method and its settings. Deciding which calls enter a
study requires a project and inclusion rules.

These decisions can happen in the same window. For example, a Soundlab
user can draw a rough interval in a Sound Explorer browser, refine it with
a Soundlab algorithm and save it through `sound`. Keeping those operations
separate lets a notebook use the same algorithm and a general recording
browser work independently of the scientific tools.

## Dependencies and installations

The four distributions live in three repositories. Sound Explorer and
Soundlab share this repository, CI and integration tests. Each has its own
`pyproject.toml`, wheel, version, release and manual. The other repositories
are [sound](https://github.com/gbeckers/sound) and
[Notelab](https://github.com/gbeckers/notelab).

The arrows show dependencies within this ecosystem. Each GUI extra adds
to the corresponding base installation.

```text
soundexplorer  ─────► sound
soundlab       ─────► sound
soundlab[gui]  ─────► soundexplorer
notelab        ─────► sound + soundlab
notelab[gui]   ─────► soundexplorer
```

- A person organizing recordings can install Sound Explorer alone with
  its dependencies. The browser has no dependency on Soundlab.
- Importing the computational parts of Soundlab and Notelab must work
  without Qt. A script that measures a call should also run on a machine
  without a desktop session.
- The GUI extras bring in the browser. Keep imports of widgets and audio
  devices on the application side of the interface.
- `Sound.browse()` is a convenience in `sound`. It imports Sound Explorer
  when called. This keeps ordinary recording access independent of Qt.

When adding a dependency, check the installed packages in fresh
environments. A development environment with all four source trees on
the import path can hide an undeclared dependency.

## Recording identity and coordinates

### Choose the description explicitly

An audio path identifies a file. A sound description determines which
samples appear at which positions, how channels are arranged and how to
interpret time and amplitude. The same file can occur more than once.
A list of unique source paths cannot describe a playback sequence.

`sound.open_sound(path)` opens the supplied description. Choosing a
description when several files are present belongs to the application.
For example, Notelab can keep `call.wav` as the inventory name while
opening its verified single-file correction `call.sound.yaml`. A composite
recording can instead have the sidecar's name. Playback sequences are
excluded from the recording inventory.

This distinction lets existing note sets keep their recording names when
a rate correction is added. A malformed correction needs attention.
Silently opening the raw file could give plausible measurements on the
wrong time scale.

See the [sidecar format](https://github.com/gbeckers/sound/blob/main/docs/sidecar-format.md)
and [Notelab's inventory rules](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#how-notelab-identifies-a-recording).

### Keep frames, clocks and origins together

Use integer frames on a specified sound timeline for exact alignment.
An interval `[start_frame, stop_frame)` includes the start and excludes
the stop. Its length is the difference of the two bounds. A point has a
null stop and no duration. Channel indices start at zero.

For a single file with an unchanged layout, consider a call occupying
frames `[48000, 50400)`. The file declares 48,000 Hz and a sidecar gives
an effective rate of 47,990 Hz. The call still contains 2,400 frames.

| Quantity | Value |
|---|---|
| Start in an external table on the file clock | `48000 / 48000` seconds |
| Elapsed time to the start at the corrected rate | `48000 / 47990` seconds |
| Physical duration | `2400 / 47990` seconds |
| Frequency of a bound stored as `0.1` of the sample rate | `0.1 × 47990` Hz |

The [annotation format](https://github.com/gbeckers/sound/blob/main/docs/annotation-format.md)
stores frequency bounds as fractions of the sample rate. Notelab uses
file-clock seconds for note positions and the effective rate for physical
measurements. Applying the correction twice would select different samples.

Check the layout again for recordings assembled by timestamp. A rate
change can move a segment's resolved frame offset. A matching annotation
layout establishes structural compatibility. It cannot detect replacement
audio at the same path with identical dimensions or certify that previous
measurements still apply.

### Distinguish gaps, silence and level

A gap means that samples are unavailable. A numeric fill value makes an
array convenient to read while the coverage information still identifies
the gap. Scheduled silence in a playback sequence is known audio with
zero amplitude. A detector that treats missing samples as silence could
invent an offset and a second onset.

Check coverage for the samples a method actually uses. An
[analysis episode](../soundlab/docs/episodes.md) can have a complete
target and an incomplete margin. A method that needs the margin must
account for that difference.

Keep sample units and calibration with each channel. Changing playback
volume or the colour scale of a spectrogram changes the presentation.
Reporting physical sound pressure requires suitable calibration and an
explicit reference level.

## From a marked call to a measurement

Suppose an observer marks a call on the second channel of a stereo
recording and draws a frequency band around it. The time interval, band,
channel and annotation ID describe the observation. The measurement
method determines how to use them.

```text
Sound Explorer                 Draw and edit the interval
        │
        ├── optional Soundlab review of proposed boundaries
        ▼
sound annotation document      Save the accepted interval and its origin
        │
        ├── Soundlab episode   Measure the selected interval in Python
        └── Notelab note set   Include the interval in a study
```

### Editing and review

Sound Explorer owns the selection, drawing, editing and undo operations.
`sound` owns serialization and validation. Annotation IDs are unique
within a document. Parent links can express a song and its syllables.
Preserve the document identity alongside the ID when combining sources.

Soundlab can estimate boundaries from a rough box or propose several
syllables. A proposal remains provisional during review. A saved interval
records the accepted bounds. An interval alone cannot tell a later reader
whether the annotator saw an automatic suggestion.

Method-specific information belongs in a named extension. For example,
`extensions.soundlab` can store document defaults for future searches
and the settings used for an individual result. Changing the defaults
leaves the recorded settings for that result intact. An editor should
preserve unrelated extensions and user metadata through a round trip.

See [manual annotation](../soundexplorer/docs/annotations.md),
[song review](../soundlab/docs/lab.md) and
[boundary provenance](../soundlab/docs/boundaries.md).

### Two ways to use the same interval

**In Soundlab**, `Episode.from_annotation` uses the time bounds and
retains all channels. The analyst can explicitly select channel index 1
and limit the peak search to the annotated band. The
[worked example](../soundlab/docs/annotations.md) shows those choices.

**In Notelab**, importing the document creates a snapshot. Each imported
interval receives a note ID linked to the source annotation ID through
import provenance. A subsequent edit to the document does not update
existing note sets. Import a new set to use the revised intervals.

Notelab retains the stereo call's band and channel for reference. Its
measurements currently run on both channels without automatically
restricting the analysis to the annotated band. A configured measurement
can have its own frequency limits. A peak measured on the entire spectrum
may therefore differ from the peak inside the observer's box.

Check which levels enter a study. Import includes intervals across levels
and skips points. A song and its syllables can give overlapping notes.
Select the intended tier before interpreting counts or durations.
See [Notelab annotation import](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#importing-annotation-files-from-sound).

## Scientific representations and algorithms

### Choose the quantity before the array

The question “what is the power in this bin?” needs a definition of
power, the sample units, the time grid and the frequency grid.

| Result | Window placement | Meaning |
|---|---|---|
| `sound.SpectrogramBlock.power` | Fixed grid on the sound, with validity and partial-window information | Squared one-sided peak amplitudes |
| Soundlab `Spectrogram.psd` | Complete windows centred as a group inside the target | One-sided power spectral density in squared amplitude per Hz |
| Notelab measurement `Spectrogram.Pxx` | Complete windows on the preprocessed note | Writable measurement PSD with the project's analysis settings |
| Recording overview | Windows summarized into display columns | Values for drawing the current view |

For example, summing the Soundlab PSD across frequency and multiplying
by the bin spacing gives the window-weighted mean square. Applying that
operation to `SpectrogramBlock.power` would give the wrong quantity.
Soundlab's `Analysis` uses uncalibrated amplitudes.

Soundlab times are measured from the first target sample to the energy
centre of each window. Retain the target origin when placing a contour
on a recording. Zero padding decreases the bin spacing while the window
still limits the ability to resolve nearby tones. Measures that depend on
how power is distributed among bins, such as entropy and flatness, need
an explicit choice of grid.

See [fixed-grid spectra](https://github.com/gbeckers/sound/blob/main/docs/spectrogram.md),
[Soundlab representations](../soundlab/docs/representations.md) and
[Notelab measurement definitions](https://github.com/gbeckers/notelab/blob/main/docs/measure_definitions.md#the-spectrogram).

### Array conventions

| Public array | Axis order |
|---|---|
| Multichannel waveform | sample, channel |
| Spectrogram coefficients, power or PSD | time, frequency, channel |
| Mean spectrum | frequency, channel |
| Contour values | time, channel |

Use `timeaxis`, `frequencyaxis` and `channelaxis` on the representation
being reduced. The frequency axis is 1 on a spectrogram and 0 on a
spectrum. Soundlab and Notelab retain a channel axis for mono spectrograms.
For `sound.SpectrogramBlock` an integer channel selector drops it and
`channelaxis` becomes `None`. Use a list selector to retain the axis.
Passing `None` to a NumPy reduction can collapse every dimension.

A renderer can transpose a selected channel to put time on the horizontal
axis. Keep that conversion at the point of drawing. Private cache layouts
can differ from the public arrays.

### Reuse calculations and preserve study decisions

Soundlab's `Analysis` evaluates representations on demand for one episode
and reuses results on matching grids. A notebook can inspect the waveform,
the spectrum and a peak-frequency contour without constructing a project.

Notelab's `NoteContext` resolves registered dependencies and reuses results
for one note. Notelab owns preprocessing, measurement settings, handling
of failures, plot overlays and the mapping to named result columns.
Its adapters can call Soundlab for a numerical operation while retaining
those decisions.

For the shared PSD path, Notelab supplies the samples, effective sample
rate, window coefficients, hop and FFT length to Soundlab. It takes a
writable copy of the read-only result. A peak contour can then use the
current values in that copy. The two PSD arrays can be compared directly
once their inputs match. Notelab also supports other transform settings,
including magnitude scaling for overviews.

Soundlab computes [amplitude envelopes and pulses](../soundlab/docs/pulses.md)
and summarizes pulse intervals. Notelab chooses whether to supply recorded
margins. With margins enabled, neighbouring audio contributes to overlapping
windows, but only peaks centred within the note count.

See [Soundlab features](../soundlab/docs/features.md) and
[adding measurements to Notelab](https://github.com/gbeckers/notelab/blob/main/docs/extending.md).

### When similar methods should stay separate

Soundlab refines a rough interval on a chosen channel. Its band level
uses the squared sum of the taper coefficients in the normalization.
The method can interpolate threshold crossings in dB and split an
interval at dips in the level.

Notelab's recording-wide band energy detector estimates mean square
in a band. It uses separate onset and offset thresholds and places
boundaries on its frame grid. The same numeric threshold can select
different events in the two methods.

Before sharing detector code, compare the normalization, background
estimate, crossing rule and treatment of gaps. Check detection accuracy
and boundary timing separately. See [Soundlab segmentation](../soundlab/docs/segmentation.md)
and [Notelab detection](https://github.com/gbeckers/notelab/blob/main/docs/detection.md).

## Browsing long recordings

Sound Explorer supplies an embeddable [browser panel](../soundexplorer/docs/embedding.md).
It handles navigation, signal views, selection and playback controls.
The host supplies the recording and any specialist controls. Soundlab
adds annotation and review tools. Notelab connects the view to the
project's notes and can supply cached summaries on a compatible grid.

The [overview mode](../soundexplorer/docs/overview.md) determines what
an observer can conclude from an apparently empty part of the display.

- In Progressive mode, a sampled scan can finish without ever visiting
  a brief call. Zooming in far enough switches to a complete scan.
- A complete overview visits every valid window on its grid. A short
  stretch of audio between gaps can still fall between window centres.
- A cached overview can reuse earlier work. Pooling into different display
  columns can shift where an event appears. Check the sampling mode and
  zoom in before judging an exact boundary.

A cache needs both a matching grid and a current recording description.
Notelab checks the sidecar and the ordered sources of a composite
recording. Its [cache checks](https://github.com/gbeckers/notelab/blob/main/docs/projects.md#overview-cache-checks)
use file attributes for audio, so a replacement that preserves those
attributes can escape detection.

Read the source samples for measurements. When processing long recordings
in blocks, anchor windows to the recording grid and carry enough context
across block boundaries. Changing the block size should leave the selected
samples, event times and numerical definitions unchanged.

## Where to add a feature

| Proposed change | Starting point | Reason |
|---|---|---|
| Read another recording format | `sound` | All clients need the same sample and clock interpretation. |
| Store a new calibration field | `sound` | The sidecar defines its units, validation and meaning. |
| Edit that field in a form | Sound Explorer | General recording management belongs in the desktop application. |
| Add a way to navigate or compare channels | Sound Explorer | Other applications can reuse the browser control. |
| Compute a new spectral statistic | Soundlab | A function on arrays can serve notebooks and batch analysis. |
| Recognize syllables from examples | Soundlab | The algorithm should be callable independently of the review interface. |
| Build a birdsong syntax editor | Soundlab GUI | Specialist decisions can use the general browser. |
| Add a measurement column for the statistic | Notelab | A study must specify inputs, settings, units and missing values. |
| Compare detections across a project | Notelab | The task needs recording identities, note sets and study provenance. |

These examples guide placement of future work. For a feature spanning
several rows, start with the smallest operation another client can use.
For instance, test a new statistic on a known distribution before
registering a study measurement or adding a plot.

## Changing a shared implementation

Use the following checks when replacing a local calculation with a
shared one or changing a convention that crosses a package boundary.

1. **Write down the comparison.** Record the source, sample units, rate,
   preprocessing, channel selection, target and margins. Resolve settings
   to actual window coefficients, sample counts and frequency bins.
2. **Capture a baseline.** Keep representative values, coordinates,
   missing results, failure cases and table schemas with the package
   versions that produced them. Use a copy of study data for comparisons.
3. **Check simple cases independently.** Use a tone with a known frequency,
   silence, a gap and different signals on two channels. Unequal time and
   frequency dimensions expose an accidental transpose. Compare different
   block sizes and include events that cross a block boundary.
4. **Compare the study outputs.** Check note identity, row inclusion,
   units and time origins as well as numerical values. Investigate changes
   before adjusting tolerances. Regression agreement shows continuity
   with the earlier implementation. Scientific validity also requires
   independent evidence for the method.
5. **Check distribution and ownership.** Exercise the installed headless
   and GUI combinations. Review provenance and licence compatibility before
   moving code between GPL-3.0-or-later Notelab and the three BSD-3-Clause
   packages. Record intentional changes in the relevant package manual
   and release notes.
