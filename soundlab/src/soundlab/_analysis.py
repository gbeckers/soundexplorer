"""Lazy, episode-local analysis of audio."""

from __future__ import annotations

from collections.abc import Callable, Hashable
from dataclasses import dataclass, field, replace
from typing import Self, TypeVar, cast

import numpy as np
from numpy.typing import NDArray

from sound import Sound

from ._episode import Episode
from .representations import (
    AmplitudeEnvelope,
    Contour,
    Pulses,
    Spectrogram,
    SpectrogramGrid,
    SpectrogramSettings,
    Spectrum,
    amplitude_envelope,
    detect_pulses,
)
from .representations.contour import _band, _peaks
from .representations.spectrogram import _transform

_Inputs = TypeVar("_Inputs", bound=Hashable)
_Result = TypeVar("_Result")


@dataclass(frozen=True)
class AnalysisSettings:
    """Immutable defaults for the target spectrogram and its derived representations."""

    spectrogram: SpectrogramSettings = field(default_factory=SpectrogramSettings)

    def __post_init__(self) -> None:
        if not isinstance(self.spectrogram, SpectrogramSettings):
            raise TypeError("spectrogram must be SpectrogramSettings")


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

    @property
    def spectrogram(self) -> Spectrogram:
        """One-sided PSD of complete windows inside the target."""
        return self.get_spectrogram(self.settings.spectrogram)

    @property
    def spectrogram_unpadded(self) -> Spectrogram:
        """Use the default window and hop with no FFT padding."""
        return self.get_spectrogram(
            replace(self.settings.spectrogram, max_bin_spacing=None)
        )

    def get_spectrogram(self, settings: SpectrogramSettings) -> Spectrogram:
        """Reuse results with identical resolved settings at the target rate."""
        grid = settings.resolve(self.episode.samplerate)
        return self._cached(_spectrogram, grid)

    @property
    def amplitude_envelope(self) -> AmplitudeEnvelope:
        """The target's full-band pulse envelope without margins."""
        return self.get_amplitude_envelope()

    def get_amplitude_envelope(
        self,
        *,
        window_ms: float = 15,
        hop_ms: float = 1,
        band: tuple[float, float] | None = None,
        use_margins: bool = False,
        include_flatness: bool = False,
    ) -> AmplitudeEnvelope:
        """Compute a band envelope, optionally extending into available margins."""
        if not isinstance(use_margins, bool):
            raise TypeError("use_margins must be a boolean")
        if not isinstance(include_flatness, bool):
            raise TypeError("include_flatness must be a boolean")
        return self._cached(
            _envelope, (window_ms, hop_ms, band, use_margins, include_flatness)
        )

    @property
    def pulses(self) -> Pulses:
        """Pulses in the default target envelope without margins."""
        return self.get_pulses()

    def get_pulses(
        self,
        *,
        window_ms: float = 15,
        hop_ms: float = 1,
        band: tuple[float, float] | None = None,
        use_margins: bool = False,
        min_interval_ms: float = 40,
        prominence: float = 0.3,
        min_flatness_db: float | None = None,
    ) -> Pulses:
        """Detect pulses, reusing the envelope when only peak criteria change."""
        envelope = self.get_amplitude_envelope(
            window_ms=window_ms,
            hop_ms=hop_ms,
            band=band,
            use_margins=use_margins,
            include_flatness=min_flatness_db is not None,
        )
        return self._cached(
            _pulses, (envelope, min_interval_ms, prominence, min_flatness_db)
        )

    @property
    def spectrum(self) -> Spectrum:
        """Time average of the default target PSD."""
        return self._cached(_spectrum, self.spectrogram)

    @property
    def peak_frequency(self) -> Contour:
        """Strongest bin in Hz across the full default spectrogram."""
        return self.get_peak_frequency()

    def get_peak_frequency(
        self, *, low: float | None = None, high: float | None = None
    ) -> Contour:
        """Find peaks within inclusive frequency bounds in Hz using the default PSD."""
        spg = self.spectrogram
        return self._cached(_peak_frequency, _band(spg, low, high))


def _envelope(
    analysis: Analysis,
    inputs: tuple[float, float, tuple[float, float] | None, bool, bool],
) -> AmplitudeEnvelope:
    window, hop, band, margins, include_flatness = inputs
    episode = analysis.episode
    return amplitude_envelope(
        analysis.waveform_with_margins if margins else analysis.waveform,
        episode.samplerate,
        window_ms=window,
        hop_ms=hop,
        band=band,
        include_flatness=include_flatness,
        target=(episode.start, episode.stop) if margins else None,
    )


def _pulses(
    analysis: Analysis, inputs: tuple[AmplitudeEnvelope, float, float, float | None]
) -> Pulses:
    envelope, interval, prominence, threshold = inputs
    return detect_pulses(
        envelope,
        min_interval_ms=interval,
        prominence=prominence,
        min_flatness_db=threshold,
    )


def _spectrogram(analysis: Analysis, grid: SpectrogramGrid) -> Spectrogram:
    return _transform(analysis.waveform, grid)


def _spectrum(analysis: Analysis, spg: Spectrogram) -> Spectrum:
    return spg.mean_spectrum()


def _peak_frequency(analysis: Analysis, band: tuple[int, int]) -> Contour:
    return _peaks(analysis.spectrogram, *band)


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
