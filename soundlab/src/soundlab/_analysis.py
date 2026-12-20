"""Lazy, episode-local analysis of audio."""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass, field
from typing import Self, TypeVar, cast

import numpy as np
from numpy.typing import NDArray

from sound import Sound

from ._episode import Episode

_Inputs = TypeVar("_Inputs", bound=Hashable)
_Result = TypeVar("_Result")


@dataclass(frozen=True)
class AnalysisSettings:
    """Immutable defaults for an analysis. Waveforms have no adjustable settings."""


@dataclass(frozen=True, eq=False, init=False)
class Analysis:
    """Compute and reuse representations of one episode on demand.

    Pass an Episode or a Sound to use the whole sound as the target.
    Construction reads no samples. Keep borrowed audio open and unchanged
    for the lifetime of the analysis, or materialize the episode first.
    Each analysis owns its cache and is intended for use by one worker.
    """

    episode: Episode
    settings: AnalysisSettings
    _cache: dict[tuple[object, Hashable], object] = field(init=False, repr=False)

    def __init__(
        self, episode: Episode | Sound, *, settings: AnalysisSettings | None = None
    ) -> None:
        if isinstance(episode, Sound):
            episode = Episode(episode)
        if not isinstance(episode, Episode):
            raise TypeError("expected an Episode or Sound")
        if settings is None:
            settings = AnalysisSettings()
        if not isinstance(settings, AnalysisSettings):
            raise TypeError("settings must be AnalysisSettings")
        object.__setattr__(self, "episode", episode)
        object.__setattr__(self, "settings", settings)
        object.__setattr__(self, "_cache", {})

    def with_settings(self, settings: AnalysisSettings) -> Self:
        """Return a new analysis of the same episode with an empty cache."""
        return type(self)(self.episode, settings=settings)

    def clear_cache(self) -> None:
        """Release all cached results. Existing references remain usable."""
        self._cache.clear()

    def _cached(
        self, compute: Callable[[Analysis, _Inputs], _Result], inputs: _Inputs
    ) -> _Result:
        """Cache successful computations by function and resolved inputs."""
        key = (compute, inputs)
        if key not in self._cache:
            self._cache[key] = compute(self, inputs)
        return cast(_Result, self._cache[key])

    @property
    def waveform(self) -> NDArray[np.float64]:
        """Read-only uncalibrated target amplitudes, shaped (frames, channels).

        Raises ValueError for missing target frames, even with numeric gap fill.
        """
        return self._cached(_waveform, False)

    @property
    def waveform_with_margins(self) -> NDArray[np.float64]:
        """Read-only amplitudes including both available margins.

        Uses the same conventions as waveform. Raises ValueError for missing
        frames anywhere in the episode.
        """
        if self.episode.nframes == self.episode.sound.nframes:
            return self.waveform
        return self._cached(_waveform, True)


def _waveform(analysis: Analysis, with_margins: bool) -> NDArray[np.float64]:
    episode = analysis.episode
    if with_margins:
        if not episode.complete:
            raise ValueError("missing audio in the episode including margins")
        source = episode.sound
    else:
        if not episode.target_complete:
            raise ValueError("missing audio in the target")
        if (_waveform, True) in analysis._cache:
            return analysis.waveform_with_margins[episode.start : episode.stop]
        source = episode.target

    values = source.read_frames().astype(np.float64, copy=False)
    fmt = source.sample_format
    if fmt.kind == "pcm":
        # Conversion from integer codes allocated a fresh float64 array.
        # PCM24 uses right-aligned codes in an int32 container.
        if fmt.unsigned:
            values -= 128
        values /= 1 << (fmt.bits - 1)

    # Immutable backing also prevents switching the WRITEABLE flag back on.
    return np.frombuffer(values.tobytes(), dtype=np.float64).reshape(values.shape)
