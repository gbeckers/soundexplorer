"""Band amplitude on a regular grid of complete Hann windows."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from ..features import spectral_flatness
from ._arrays import Array, number, readonly
from .spectrogram import _frames, _positive, spectrogram_from_frames


@dataclass(frozen=True, eq=False)
class AmplitudeEnvelope:
    """Band amplitude in (time, channel) order at target-relative times in seconds.

    Values are the square root of the sum of one-sided PSD bins, without
    multiplying by the bin spacing. They are neither RMS nor calibrated levels.
    The target spans [0, duration). Values outside it are context.
    """

    times: Array
    values: Array
    samplerate: float
    window_frames: int
    hop_frames: int
    fft_frames: int
    band: tuple[float, float] | None
    duration: float
    flatness_db: Array | None = None

    @property
    def timeaxis(self) -> int:
        """Index of time in values."""
        return 0

    @property
    def channelaxis(self) -> int:
        """Index of channel in values."""
        return 1

    def __post_init__(self) -> None:
        if (
            self.times.ndim != 1
            or self.values.ndim != 2
            or not len(self.times)
            or len(self.times) != len(self.values)
            or not self.values.shape[1]
        ):
            raise ValueError(
                "expected one time per envelope row and at least one channel"
            )
        if not np.all(np.isfinite(self.values)) or np.any(self.values < 0):
            raise ValueError("envelope values must be finite and nonnegative")
        if not np.all(np.isfinite(self.times)) or np.any(np.diff(self.times) <= 0):
            raise ValueError("envelope times must be finite and increasing")
        if self.flatness_db is not None:
            if self.flatness_db.shape != self.values.shape:
                raise ValueError("flatness must match envelope shape")
            object.__setattr__(self, "flatness_db", readonly(self.flatness_db))
        object.__setattr__(self, "times", readonly(self.times))
        object.__setattr__(self, "values", readonly(self.values))


def amplitude_envelope(
    samples: ArrayLike,
    samplerate: float,
    *,
    window_ms: float = 15,
    hop_ms: float = 1,
    band: tuple[float, float] | None = None,
    include_flatness: bool = False,
    target: tuple[int, int] | None = None,
) -> AmplitudeEnvelope:
    """Compute a band amplitude envelope of mono or (frame, channel) samples.

    Supply a frequency pair in Hz (inclusive), or None for all bins.
    Set include_flatness to retain spectral flatness in dB on the same
    grid and band (at least two bins) for filtering pulse candidates.
    Window and hop round independently to samples, ties to even.
    With a target (start, stop) in frames, use the surrounding samples
    as margins, extending the target grid by whole hops without padding.
    The target must contain at least one full window. Requires soundlab[pulses].
    """
    try:
        from scipy.signal.windows import hann
    except ImportError as exc:
        raise ImportError(
            'Install the pulse tools with pip install "soundlab[pulses]"'
        ) from exc

    if not isinstance(include_flatness, bool):
        raise TypeError("include_flatness must be a boolean")
    rate = _positive(samplerate, "samplerate")
    width = round(_positive(window_ms, "window_ms") * rate / 1000)
    hop = round(_positive(hop_ms, "hop_ms") * rate / 1000)
    if width < 4 or not 1 <= hop <= width:
        raise ValueError(
            "need a window of at least four samples and a hop of 1 to window length"
        )
    fft = 1 << (width - 1).bit_length()
    data = np.asarray(samples)
    if data.ndim not in (1, 2):
        raise ValueError("expected mono or (frame, channel) samples")
    start, stop = (0, len(data)) if target is None else target
    start, stop = _frames(start, "start"), _frames(stop, "stop")
    if not 0 <= start < stop <= len(data):
        raise ValueError("target must be a nonempty interval within samples")
    length = stop - start
    if length < width:
        raise ValueError("target is shorter than the envelope window")

    # The first full target window is centred on the residual samples.
    # Extend its lattice into real context, trimming any partial hops.
    first = start + ((length - width) % hop) // 2
    left = first % hop
    right = len(data) - (len(data) - left - width) % hop
    taper = hann(width, sym=False)
    spg = spectrogram_from_frames(
        data[left:right], rate, window=taper, hop_frames=hop, fft_frames=fft
    )
    frequencies = spg.frequencies
    inband = np.ones(len(frequencies), dtype=bool)
    if band is not None:
        if len(band) != 2:
            raise ValueError("band must contain two frequencies")
        low, high = number(band[0], "low"), number(band[1], "high")
        if not 0 <= low < high:
            raise ValueError("band must satisfy 0 <= low < high")
        band = (low, high)
        inband = (frequencies >= low) & (frequencies <= high)
        if not inband.any():
            raise ValueError("frequency band contains no bins")
    power = spg.psd[:, inband, :]
    values = np.sqrt(power.sum(axis=spg.frequencyaxis))
    flatness = (
        np.asarray(spectral_flatness(power, axis=spg.frequencyaxis))
        if include_flatness
        else None
    )
    # Add offsets before division to keep target times identical on extension.
    centre = np.average(np.arange(width), weights=taper**2)
    starts = left - start + np.arange(len(values)) * hop
    times = (starts + centre) / rate
    # The periodic Hann energy centre is exactly width/2. Keep roundoff
    # from changing membership at either boundary of the half-open target.
    if width % 2 == 0:
        times[starts == -(width // 2)] = 0.0
        times[starts == length - width // 2] = length / rate
    return AmplitudeEnvelope(
        times, values, rate, width, hop, fft, band, length / rate, flatness
    )
