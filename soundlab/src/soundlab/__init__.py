"""Bioacoustic analysis in Python.

Select an interval of a ``sound.Sound`` with :class:`Episode`. Use
:class:`Analysis` to compute and reuse waveforms, spectrograms, mean
spectra, peak frequency contours, amplitude envelopes and pulses. The functions in
:mod:`soundlab.representations` and :mod:`soundlab.features` also
work directly with arrays.

Use :func:`snap` for the outer boundaries of a sound or :func:`split`
for the individual events in a selection. :func:`snapped` and
:func:`split_into` return annotations with the settings and background
used in the search.

The library runs without Qt. Interactive annotation and review require
the optional GUI extra. Algorithms and settings may change between releases.
"""

from ._analysis import Analysis, AnalysisSettings
from ._boundaries import (
    Background,
    BoundaryInfo,
    Box,
    boundary_info,
    manual,
    snap_settings,
    with_snap_settings,
)
from ._edges import (
    Edges,
    band_level,
    find_again,
    find_sounds,
    floor_of,
    overlapping,
    snap,
    snapped,
    split,
    split_into,
)
from ._episode import Episode, EpisodeOrigin
from ._snapsettings import SnapSettings
from .representations import (
    AmplitudeEnvelope,
    Contour,
    Pulses,
    Spectrogram,
    SpectrogramGrid,
    SpectrogramSettings,
    Spectrum,
)

__all__ = [
    "AmplitudeEnvelope",
    "Analysis",
    "AnalysisSettings",
    "Background",
    "BoundaryInfo",
    "Box",
    "Contour",
    "Edges",
    "Episode",
    "EpisodeOrigin",
    "Pulses",
    "SnapSettings",
    "Spectrogram",
    "SpectrogramGrid",
    "SpectrogramSettings",
    "Spectrum",
    "band_level",
    "boundary_info",
    "find_again",
    "find_sounds",
    "floor_of",
    "manual",
    "overlapping",
    "snap",
    "snap_settings",
    "snapped",
    "split",
    "split_into",
    "with_snap_settings",
]
