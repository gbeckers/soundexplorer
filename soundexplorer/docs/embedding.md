# Embedding the sound browser

Use `BrowserPanel` from `soundexplorer.browser` to put the browser in a
PySide6 application. It contains the spectrogram, oscillogram, channel and
playback controls, settings, and selection measurements. The host chooses
the recording and supplies any project-specific controls.

For examples of how Soundlab and Notelab use the panel, see
[Browsing long recordings](https://github.com/gbeckers/soundexplorer/blob/main/docs/ecosystem-design.md#browsing-long-recordings)
in the ecosystem design guide.

## A small application

With Sound Explorer installed, run this example from the repository root.
Pass two recordings to try switching between them. Shift-drag a rectangle in the
spectrogram and click **Zoom to selection** to inspect it.

```console
python examples/embedded_browser.py first.wav second.sound.yaml
```

```{literalinclude} ../../examples/embedded_browser.py
:language: python
```

## Recording lifetime

Create and operate the panel on the Qt GUI thread. The host owns the
application and event loop. Keep the same panel when switching recordings.

- `panel.open(path)` opens the specified audio file or sound sidecar.
  The panel closes its readers when you replace or release the recording.
  On failure it returns `False`, displays the error and clears the previous
  recording, selection, annotations and edit history. The attempted path
  remains available for `panel.reload()`.
- `panel.show_sound(sound, title)` borrows an open Sound. Keep it open
  until the panel releases it. Its readers share that object across
  threads. Use a path for independent readers. A borrowed Sound has no
  panel path, even if the Sound itself has a source file.
- `panel.reload()` reopens a path. When frame and channel counts match,
  it restores the time view, channels and selection in frames and Hz.
  The visible frequency range carries across recordings within the new
  Nyquist limit. Use `panel.view.show_all_frequencies()` to reset it.
- `panel.release()` stops playback and readers, requests cancellation of
  any selection export, waits for it to finish and restores the initial hint.
  Call it when the host accepts a close or before removing the panel
  permanently. Hiding a widget can leave its readers running.
  Use `panel.show_message(text)` for the same cleanup with a custom message.

Listen to `panel.changed` for a new recording or message. Check
`panel.sound is not None` before using the recording. Tools that open
their own reader through `panel.source.open()` must retain that Source
and call **the same source's** `close(reader)` when done.

## Spectrogram window

Call `panel.set_window_ms(12.5)` before or after opening a recording.
`panel.window_ms` is the requested duration in milliseconds. Once a
recording is open, `panel.view.settings.nfft` is the resolved number of
frames. The panel recalculates it when the effective sample rate changes.
See [display settings](settings.md#spectrogram) for rounding and limits.

An overview provider still receives `request.nfft` in frames. Check that
length, the padding and the rest of the grid before reusing a cache.

## Navigation and interaction

Let `view = panel.view`. Time coordinates are frames counted from zero,
with an exclusive stop. Multiply seconds by `panel.sound.samplerate` to
get frames. The view and selection can have fractional endpoints.
Frequency coordinates in the view are Hz.

| Task | Public interface |
| --- | --- |
| Show a region | `view.set_view(start, stop)` and `view.set_band(low, high)`. Read back `start`, `stop`, `low` and `high` on the view for the actual bounds after zoom limits. |
| Select a region | `view.select(start, stop, low, high)`. Omit both frequencies for the full band. `view.clear_selection()` sets `view.selection` to `None`. |
| Show and listen to channels | `panel.show_channels([0, 1])` displays zero-based channels in ascending order. `view.listen(1)` chooses a visible channel. `view.played` accounts for stereo. |
| Control playback | `panel.toggle_play()` starts, pauses or resumes. Reuse `panel.play_action` and `panel.stop_action` in menus or toolbars. Without a selection playback starts at the left of the view and continues to the end of the recording. |
| Respond to a drag | `view.selection_made` carries `True` for a new selection and `False` for an adjusted edge. Programmatic selection changes emit `view.changed` without simulating a drag. |
| Respond to a click | `view.clicked` supplies widget-local x and y. `view.frame_at(x)` returns a fractional frame, extrapolating in the margins. `view.annotation_at(x, y)` returns an index or `None`. |

Keep handlers for `view.changed` lightweight. Pointer motion, scan progress
and intermediate changes during a recording switch can all trigger it.

## Saving a selection and exporting annotations

`panel.save_selection("excerpt.wav")` returns whether the background write
started. Listen for `panel.saved` to learn when the file is ready. If you
need to wait for an active write, `panel.finish_saving(timeout=30.0)` waits
up to 30 seconds. A timeout does not cancel the write.

For annotations managed by the browser, `panel.export_raven("calls.txt")`
returns whether it wrote the table. Supply the `.txt` extension explicitly.
The browser cannot export host-managed annotations through this method.

Both methods default to `overwrite=False`. If your application passes
`overwrite=True`, obtain confirmation first. For WAVE exports include the
matching sidecar in that confirmation. Saving `excerpt.wav` can replace or
remove `excerpt.sound.yaml` even if the audio file did not exist.

## Annotations and tools

By default, the panel automatically looks for the annotation document associated with
the Sound's exact source path and the chosen variant. This also applies
to a borrowed Sound with a source path. Check `panel.annotations_error`
before treating an empty list as evidence that nothing was annotated.

Use `view.set_highlighted(index)` to highlight an entry in
`panel.annotations`, or pass `None` to clear the highlight.
`panel.select_annotation(index)` selects an interval and converts its
frequency bounds to Hz. A point has no duration and leaves the selection
unchanged. Resolve indices again after `panel.annotations_changed`.
Keep the annotation ID if you need to follow an entry across edits.

Treat the list as read-only. **Saving edits writes the associated file.**
For example, `panel.store_annotations(items)` replaces the whole list.
Use `panel.annotation_document` for source information and extensions.

Use `panel.add_below_view(widget)` for controls like the example's button,
`panel.add_settings(widget)` for a settings group and
`panel.add_status(callback)` for a short status message. See the
[reference](api.md#building-on-the-browser) for the tool interface.

For a group that folds like the built-in sections, pass a widget containing
the controls and give it a unique, stable key. The title can change while
the key stays the same.

```python
section = panel.add_settings_section("measurements", "Measurements", controls,
                                     expanded=False)
section.setExpanded(True)  # for example, when starting a measurement
```

`panel.restore(store)` remembers the expansion of each section, including
those added later. If your application manages the view itself, use
`panel.restore_sections(store)` to remember just the folds in a Qt
`QSettings` store.

## Host-managed annotations

If your application already stores annotations, choose
`BrowserPanel(external_annotations=True)` **before opening the recording**.
This setting lasts for the panel's lifetime. It skips discovery of adjacent
annotation files for paths and borrowed Sounds alike. The panel still reads
the recording, including a sound sidecar if you open one.

```python
from sound import Annotation
from soundexplorer.browser import BrowserPanel

panel = BrowserPanel(external_annotations=True)
panel.annotation_activated.connect(print)
if panel.open("recording.wav"):
    panel.set_external_annotations([
        Annotation(0, id="start", label="Start"),
        Annotation(panel.sound.nframes, id="end", label="End"),
    ])
    panel.highlight_annotation("start")
```

Supply an iterable of `sound.Annotation` objects in display order. Use the
project's stable IDs so a highlight survives reordering. The panel checks
IDs, parent links, frame bounds and channel indices. With an iterable the
host is responsible for matching the recording. Passing a bound
`sound.AnnotationFile` also checks source compatibility. A validation
failure leaves the previous document and highlight intact.

- Clicking a visible annotation highlights it and emits
  `annotation_activated` with its ID. It leaves the selection alone.
  Calling `highlight_annotation(id)` from the host emits no activation.
  A missing ID or `None` clears the highlight.
- The host saves edits and calls `set_external_annotations(items)` again
  to refresh the display. Pass an empty list to clear it. Browser annotation
  editing, undo, redo and Raven export are disabled. Audio playback and
  saving an audio selection remain available.
- Opening, reloading or releasing a recording clears the supplied list.
  Supply the new list after a successful open or from a handler for
  `panel.changed` that checks `panel.sound`.

### Try the interaction

```console
python examples/external_annotations.py recording.wav
```

Shift-drag around a sound and click **Add selection**. Repeat elsewhere.
Click either box to update the dropdown, or choose a mark from the
dropdown to zoom to it. This example discards its marks on close.

```{literalinclude} ../../examples/external_annotations.py
:language: python
```

## Supplying a display overview

Pass an `overview_provider` to `BrowserPanel` or `SpectrogramView` to change
how the display gets its data. By default the browser starts a progressive
scan for each view. It samples long intervals and keeps no disk cache.
The Overview control lets users switch to a complete scan. Supplying an
explicit provider hides this control and takes precedence over saved
preferences. A standalone `SpectrogramView` also accepts
`ViewSettings(overview="complete")` through its `apply` method.
Selection measurements, playback and audio export still read the Sound
independently, even when a host supplies the display.

At two frames per pixel or closer, the browser reads visible samples on
the same worker thread before running the provider. These samples supply
the detailed oscillogram and pointer values. The provider continues to
supply the spectrogram. See [Inspecting individual samples](browser.md#inspecting-individual-samples).

For example, this provider records the range of each request and delegates
the work to the standard scanner.

```python
from soundexplorer.browser import BrowserPanel
from soundexplorer.overview import OverviewJob, OverviewRequest, progressive_overview

def traced_overview(request: OverviewRequest) -> OverviewJob:
    print(request.start, request.stop, request.width, request.channels)
    return progressive_overview(request)

panel = BrowserPanel(overview_provider=traced_overview)
```

A request describes one time range in recording frames, across the full
frequency range. The browser requests new data when the time range, width,
channels, FFT window length or padding changes. It can reuse the same data
for changes in frequency zoom, colour scale or mean versus maximum power.

### Sampling the spectrogram grid

For windows of at least four frames, `progressive_overview` uses the same
fixed grid and linear power as `complete_overview`. If every column contains
at most 64 grid centres, both providers run the same complete scan.

Otherwise, each column's grid rows are divided into 32 consecutive groups
whose sizes differ by at most one. A seeded generator selects one row
uniformly from each group. Each round visits one group across the view.
Repeating a request repeats the choices. Changing the view can change
which rows are selected. Centres in gaps contribute nothing and are never
replaced. The mean gives each contributing spectrum equal weight.

The browser requests up to 64 selected rows at a time with
`Spectrogram.read_rows`. It uses the returned samples for the oscillogram,
excluding missing positions at boundaries. This saves a second audio read
per window. The worker checks for cancellation between batches.

The sampled oscillogram uses the portion of each selected window inside
its group, column and contiguous stretch of audio. The hop in the status
line describes the underlying grid. The spacing between sampled windows
varies. Use `status.sampled` to distinguish a sampled scan from a complete
one, including after the last round.

For two- or three-frame windows, `progressive_overview` uses the
view-relative scanner, which subtracts each window's mean. Its
`status.hop_frames` is `None`.

### Scanning the complete spectrogram grid

To include brief events that a sampled scan could skip, supply
`complete_overview`. It requires a window of at least four frames.

```python
from soundexplorer.browser import BrowserPanel
from soundexplorer.overview import complete_overview

panel = BrowserPanel(overview_provider=complete_overview)
```

The provider uses a periodic Hann window of `request.nfft` frames, a
quarter-window hop rounded to whole frames and the requested FFT padding.
It leaves the mean in place. The grid stays anchored to the Sound as you
pan. Each column includes all valid centres from its left edge up to but
excluding its right edge. Windows may extend beyond the view. At recording
boundaries and gaps, the transform uses zero extension within each window
without borrowing samples across the gap. Intentional silence in a sequence
counts as audio.

For each bin the provider computes the mean and maximum of linear power
before conversion to decibels. The pointer reports the column statistic.
At high zoom the browser extends each spectrum visually by up to half a
hop within the same contiguous extent. Columns between centres retain
zero contributions in the overview result. The pointer guide and
`level_at()` report the level of the spectrum used for the colour wherever
one is drawn. A short stretch of audio can fall entirely between centres.
`status.missed_extents` counts visible stretches with no centre, even when
another stretch contributes to the same column.

The waveform includes every defined sample at an integer frame position
in the column, independently of spectral coverage. This requires a separate
audio read per block. The scan progresses from left to right, skips gaps
and keeps only block data and display summaries in memory. Long recordings
can take considerable time to scan again after a pan or zoom.

### Displaying cached columns

A host can supply an existing overview cache through the same provider
interface. Set `OverviewStatus.cached=True` for views drawn from stored
summaries. The browser labels them **Cached overview** or **Cached sampled
scan** according to `sampled`. Report the actual source for each request.
A host can delegate finer views to `progressive_overview`.

Check that the cache belongs to the recording and matches the requested
channels, frequency bins, time grid and coverage. If a cache stores
decibels of power, convert them back to linear power before supplying the
mean and maximum. Preserve recorded silence as zero power. A column with
no contributing data must be marked unavailable.

If exact counts were discarded during pooling, pass boolean arrays for
`count` and `sample_count`. True means the corresponding spectrum or
waveform is available. The two masks may differ. The browser still uses
the Sound's coverage to distinguish gaps. Keep cache ownership in the
host and release memory maps only after the panel has stopped its reader.
A cached column can straddle a displayed boundary. Use the original Sound
for precise selections, playback and measurements.

### Implementing a provider

1. The browser calls the provider on the GUI thread. Return a fresh job
   promptly. The Sound is borrowed. Leave it open and read samples only
   during `run`. A job superseded while queued may never run.
2. The browser calls `job.run(stop)` on its reader thread. Check `stop()`
   between bounded blocks of work. Return `False` on cancellation. Otherwise
   publish a final result, mark the job done and return `True`. Raise an
   exception for a read failure. Closing the panel waits for the worker.
3. The GUI can call `job.status()` and `job.result()` concurrently with
   computation. Keep both safe and free of disk I/O. Increment the status
   version for each new picture. Set `ready` when a preview can replace
   the old view. The browser may also request an earlier partial result
   on a slow scan. Return `None` until the first data are available.
   Published arrays must remain stable while later results are computed.

The [overview types](api.md#display-overviews) are usable without Qt.
Each result supplies both statistics in linear power, with bins in
ascending frequency order. Channel order follows the request. The browser
applies calibration and converts to display levels. The current interface
uses the requested FFT grid and equal-width columns. A provider with a
different native grid must account for that difference explicitly.

### Interpreting a result

- `request.coverage` gives defined frame ranges from the Sound, including
  intentional silence. `request.edges` gives column boundaries in frames.
- `status.sampled` indicates whether the computation plan omits windows.
  A sampled job can reach `progress == 1` and still miss short events.
- `result.visited` indicates which columns have been inspected.
  `result.count` gives the number of contributing windows. A visited column
  with zero contributions can still contain a short stretch of recorded
  audio. Use recording coverage to identify gaps.
- When supplied, `result.sample_count` gives the number of waveform samples
  per column. Otherwise the browser uses window availability for both plots.
