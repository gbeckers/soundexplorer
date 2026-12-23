# Sound Explorer Python API

For reading recordings in Python, use the
[sound](https://github.com/gbeckers/sound) library. See [its reference](https://github.com/gbeckers/sound/blob/main/docs/api.md).

## Looking at a recording

Imported from `soundexplorer`. `Sound.browse()` of the sound library does the
same for a recording that is already open.

```{eval-rst}
.. autofunction:: soundexplorer.browse
```

## Building on the browser

See [Embedding the sound browser](embedding.md) for a runnable example.

```{eval-rst}
.. autoclass:: soundexplorer.browser.BrowserPanel
   :members: open, show_sound, reload, release, show_message, show_channels, window_ms, set_window_ms, toggle_play, save_selection, finish_saving, export_raven, external_annotations, set_external_annotations, highlight_annotation, select_annotation, store_annotations, add_below_view, add_settings, add_settings_section, restore_sections, add_status

.. autoclass:: soundexplorer.browser.SettingsSection
   :members: setTitle, setExpanded, isExpanded, restore

.. autoclass:: soundexplorer.browser.SpectrogramView
   :members: set_view, set_band, select, zoom_to_selection, listen, played, frame_at, annotation_at, set_highlighted

.. autoclass:: soundexplorer.browser.Source
   :members:
```

## Display overviews

The Qt-independent provider interface is in `soundexplorer.overview`.
See [Supplying a display overview](embedding.md#supplying-a-display-overview)
for the threading and cancellation rules.

```{eval-rst}
.. autoclass:: soundexplorer.overview.OverviewRequest
   :members:

.. autoclass:: soundexplorer.overview.OverviewJob
   :members:

.. autoclass:: soundexplorer.overview.OverviewStatus

.. autoclass:: soundexplorer.overview.OverviewResult
   :members:

.. autoclass:: soundexplorer.overview.ChannelOverview

.. autofunction:: soundexplorer.overview.progressive_overview

.. autofunction:: soundexplorer.overview.complete_overview
```
