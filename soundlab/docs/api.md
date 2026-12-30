# Soundlab Python API

The [ecosystem design guide](https://github.com/gbeckers/soundexplorer/blob/main/docs/ecosystem-design.md#scientific-representations-and-algorithms)
explains how Soundlab's representations relate to those in sound and Notelab.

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
.. viewcode uses one module prefix per source file. The extra anchors
   below let its backlinks reach members with different public prefixes.

.. autoclass:: soundlab.SpectrogramSettings
   :members:

.. autoclass:: soundlab.SpectrogramGrid
   :members:

.. raw:: html

   <span id="soundlab.spectrogram"></span>

.. autofunction:: soundlab.representations.spectrogram

.. raw:: html

   <span id="soundlab.spectrogram_from_frames"></span>

.. autofunction:: soundlab.representations.spectrogram_from_frames

.. autoclass:: soundlab.Spectrogram
   :members:

.. autoclass:: soundlab.Spectrum
   :members:

.. autofunction:: soundlab.representations.peak_frequency

.. raw:: html

   <span id="soundlab.representations.Contour"></span>

.. autoclass:: soundlab.Contour
   :members:
```

## Amplitude envelopes and pulses

See [Detecting pulses](pulses.md) for an example.

```{eval-rst}
.. autoclass:: soundlab.AmplitudeEnvelope
   :members:

.. autofunction:: soundlab.representations.amplitude_envelope

.. autoclass:: soundlab.Pulses
   :members:

.. autoclass:: soundlab.representations.PulseCandidate

.. autofunction:: soundlab.representations.detect_pulses

.. autoclass:: soundlab.features.PulseStatistics

.. autofunction:: soundlab.features.pulse_statistics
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

See [finding events in Python](detection.md) for examples and
[how segmentation works](segmentation.md) for the method and limitations.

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

## Optional desktop tools

Install [the desktop application](installing.md#optional-desktop-application)
to use these tools with a Sound Explorer
[BrowserPanel](https://github.com/gbeckers/soundexplorer/blob/main/soundexplorer/docs/embedding.md).

<!-- Document the Qt interface without importing it during a headless build. -->
```{eval-rst}
.. py:currentmodule:: soundlab.tools

.. py:class:: LabTools(panel)

   Add annotation mode, exemplars and settings to a browser panel.
   Create one instance per panel. It lives as long as the panel does.

   .. py:attribute:: annotator

      Controls annotation mode and the strip of exemplars.

   .. py:attribute:: form

      The settings panel for finding event boundaries.

   .. py:attribute:: own

      The recording's settings for the current level, or ``None``.

   .. py:attribute:: defaults

      Session defaults for the current level.

   .. py:attribute:: settings

      The recording's settings when present, otherwise the defaults.
      The ``snap_changed`` signal indicates a change to the settings.

   .. py:method:: set_own(settings)

      Save the recording's settings immediately. Pass ``None`` to use the
      defaults. Returns whether the change was saved. Annotation undo
      does not affect these settings.

   .. py:method:: fill_menu(menu, before=None)

      Add the annotation actions at the end of the menu or before
      the specified action.
```
