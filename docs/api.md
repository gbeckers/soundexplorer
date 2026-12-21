# Reference

What can be used from Python. Reading recordings themselves is the
[sound](https://github.com/gbeckers/sound) library's; see [its reference](https://github.com/gbeckers/sound/blob/main/docs/api.md).

## Looking at a recording

Imported from `soundexplorer`. `Sound.browse()` of the sound library does the
same for a recording that is already open.

```{eval-rst}
.. autofunction:: soundexplorer.browse
```

## Analysis episodes

See [Analysis episodes](episodes.md) for examples of extraction, margins and
source coordinates.

```{eval-rst}
.. autoclass:: soundlab.Episode
   :members:

.. autoclass:: soundlab.EpisodeOrigin

.. autoclass:: soundlab.Analysis
   :members:

.. autoclass:: soundlab.AnalysisSettings
```

## Analytical representations

See [Analytical spectrograms and peak frequencies](representations.md).

```{eval-rst}
.. autoclass:: soundlab.SpectrogramSettings
   :members:

.. autoclass:: soundlab.SpectrogramGrid
   :members:

.. autofunction:: soundlab.representations.spectrogram

.. autofunction:: soundlab.representations.spectrogram_from_frames

.. autoclass:: soundlab.Spectrogram
   :members:

.. autoclass:: soundlab.Spectrum

.. autofunction:: soundlab.representations.peak_frequency

.. autoclass:: soundlab.Contour
```

## Numerical features

See [Measuring spectra and contours](features.md) for definitions and examples.

```{eval-rst}
.. autofunction:: soundlab.features.spectral_entropy

.. autofunction:: soundlab.features.spectral_flatness

.. autofunction:: soundlab.features.weighted_moments

.. autoclass:: soundlab.features.WeightedMoments

.. autofunction:: soundlab.features.weighted_quantiles

.. autofunction:: soundlab.features.contour_statistics

.. autoclass:: soundlab.features.ContourStatistics
```

## Finding edges

Imported from `soundlab`. It is in development: what it finds and its
settings can change from one version to the next.

```{eval-rst}
.. automodule:: soundlab._edges
   :no-members:

.. autofunction:: soundlab.snap

.. autofunction:: soundlab.split

.. autofunction:: soundlab.snapped

.. autofunction:: soundlab.split_into

.. autofunction:: soundlab.find_again

.. autofunction:: soundlab.boundary_info

.. autofunction:: soundlab.manual

.. autofunction:: soundlab.snap_settings

.. autofunction:: soundlab.with_snap_settings

.. autoclass:: soundlab.Box
   :members:

.. autoclass:: soundlab.Background
   :members:

.. autoclass:: soundlab.BoundaryInfo
   :members:

.. autofunction:: soundlab.overlapping

.. autofunction:: soundlab.floor_of

.. autoclass:: soundlab.SnapSettings
   :members:

.. autoclass:: soundlab.Edges
   :members:

.. autofunction:: soundlab.band_level

.. autofunction:: soundlab.find_sounds
```

## Building on the browser

See [Embedding the sound browser](embedding.md) for a runnable example.

```{eval-rst}
.. autoclass:: soundexplorer.browser.BrowserPanel
   :members: open, show_sound, reload, release, show_message, show_channels, toggle_play, save_selection, finish_saving, export_raven, external_annotations, set_external_annotations, highlight_annotation, select_annotation, store_annotations, add_below_view, add_settings, add_status

.. autoclass:: soundexplorer.browser.SpectrogramView
   :members: set_view, set_band, select, zoom_to_selection, listen, played, frame_at, annotation_at, set_highlighted

.. autoclass:: soundexplorer.browser.Source
   :members:

.. autoclass:: soundlab.tools.LabTools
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
