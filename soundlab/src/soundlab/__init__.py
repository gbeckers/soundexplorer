"""Finding and measuring sounds in recordings, for bioacoustics.

Built on the ``sound`` library, which reads the recordings and keeps the
annotations. Here is what finds things in them: where a sound starts and
stops in a rough box (:func:`snap`), each of a run of sounds
(:func:`split`), and the settings with which that is done
(:class:`SnapSettings`). See :mod:`soundlab._edges` for how.

This package is in development: what it finds, and its settings, can change
from one version to the next. An annotation keeps the settings and the level
of the background its edges were found with, so that what was done stays
known.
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
    Contour,
    Spectrogram,
    SpectrogramGrid,
    SpectrogramSettings,
    Spectrum,
)

__all__ = [
    "Analysis",
    "AnalysisSettings",
    "Background",
    "BoundaryInfo",
    "Box",
    "Contour",
    "Edges",
    "Episode",
    "EpisodeOrigin",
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
