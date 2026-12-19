# Embedding the sound browser

Use `BrowserPanel` from `soundexplorer.browser` to put the browser in a
PySide6 application. It contains the spectrogram, oscillogram, channel and
playback controls, settings, and selection measurements. The host chooses
the recording and supplies any project-specific controls.

## A small application

With Sound Explorer installed, run this example from the repository root.
Pass two recordings to try switching between them. Shift-drag a rectangle in the
spectrogram and click **Zoom to selection** to inspect it.

```console
python examples/embedded_browser.py first.wav second.sound.yaml
```

```{literalinclude} ../examples/embedded_browser.py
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

```{literalinclude} ../examples/external_annotations.py
:language: python
```
