"""Centred, full-window power spectral densities of finite targets."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from ._arrays import Array, number, readonly
from .spectrum import Spectrum

_BLOCK_BYTES = 16 * 1024**2
_WINDOWS = ("hann", "hamming", "blackman", "boxcar", "gaussian_praat")


def _positive(value: float, name: str) -> float:
    value = number(value, name)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


@dataclass(frozen=True)
class SpectrogramSettings:
    """Physical window duration, fractional hop, taper and FFT spacing limit in Hz.

    Window names are hann, hamming, blackman, boxcar and gaussian_praat.
    Use max_bin_spacing=None for an FFT the length of the window.
    """

    window_ms: float = 10
    hop_fraction: float = 0.25
    window: str = "hann"
    max_bin_spacing: float | None = 50

    def __post_init__(self) -> None:
        for name in ("window_ms", "hop_fraction", "max_bin_spacing"):
            value = getattr(self, name)
            if name == "max_bin_spacing" and value is None:
                continue
            object.__setattr__(self, name, _positive(value, name))
        if self.hop_fraction > 1:
            raise ValueError("hop_fraction cannot exceed one")
        if not isinstance(self.window, str) or self.window not in _WINDOWS:
            raise ValueError(f"window must be one of {_WINDOWS}")

    def resolve(self, samplerate: float) -> SpectrogramGrid:
        """Resolve physical settings at the effective sample rate, rounding ties to even."""
        rate = _positive(samplerate, "samplerate")
        length = round(self.window_ms * rate / 1000)
        hop = round(length * self.hop_fraction)
        if length < 4:
            raise ValueError("window must span at least four samples")
        if hop < 1:
            raise ValueError("hop must span at least one sample")
        fft = length
        if self.max_bin_spacing is not None:
            required = max(length, math.ceil(rate / self.max_bin_spacing))
            fft = 1 << (required - 1).bit_length()
        return SpectrogramGrid(rate, self.window, length, hop, fft)


@dataclass(frozen=True)
class SpectrogramGrid:
    """Resolved sampling rate, taper and integer sample counts."""

    samplerate: float
    window: str
    window_frames: int
    hop_frames: int
    fft_frames: int

    def coefficients(self) -> Array:
        """Return the unscaled taper. Gaussian duration is its full physical length."""
        n = self.window_frames
        if self.window == "boxcar":
            return np.ones(n)
        if self.window == "gaussian_praat":
            distance = (2 * np.arange(n) + 1 - n) / n
            return np.expm1(12 * (1 - distance**2)) / np.expm1(12)
        periodic = {"hann": np.hanning, "hamming": np.hamming, "blackman": np.blackman}
        return periodic[self.window](n + 1)[:-1]


@dataclass(frozen=True, eq=False)
class Spectrogram:
    """One-sided PSD in (time, frequency, channel) order.

    Times in seconds refer to window energy centres relative to target start.
    Frequencies are in Hz. Grid records the exact transform settings.
    """

    grid: SpectrogramGrid
    times: Array
    frequencies: Array
    psd: Array

    def __post_init__(self) -> None:
        if (
            self.times.ndim != 1
            or self.frequencies.ndim != 1
            or self.psd.ndim != 3
            or self.psd.shape[:2] != (len(self.times), len(self.frequencies))
        ):
            raise ValueError("expected PSD in (time, frequency, channel) order")
        for name in ("times", "frequencies", "psd"):
            object.__setattr__(self, name, readonly(getattr(self, name)))

    @property
    def samplerate(self) -> float:
        """Effective sampling frequency in Hz."""
        return self.grid.samplerate

    @property
    def window_frames(self) -> int:
        """Physical taper length in samples."""
        return self.grid.window_frames

    @property
    def hop_frames(self) -> int:
        """Step between successive starts in samples."""
        return self.grid.hop_frames

    @property
    def fft_frames(self) -> int:
        """Transform length including any zero padding."""
        return self.grid.fft_frames

    def mean_spectrum(self) -> Spectrum:
        """Average the PSD over windows, independently for each channel."""
        return Spectrum(self.frequencies, self.psd.mean(axis=0))


def spectrogram(
    samples: ArrayLike,
    samplerate: float,
    settings: SpectrogramSettings = SpectrogramSettings(),
) -> Spectrogram:
    """Compute a one-sided PSD using only complete windows centred in the target.

    Supply finite real amplitudes in (frame, channel) order or a mono vector.
    Numeric values are used directly without PCM scaling or mean subtraction.
    A target shorter than the resolved window raises ValueError.
    """
    return _transform(samples, settings.resolve(samplerate))


def _transform(samples: ArrayLike, grid: SpectrogramGrid) -> Spectrogram:
    data = np.asarray(samples)
    if data.ndim == 1:
        data = data[:, None]
    if data.ndim != 2 or data.shape[1] == 0 or data.dtype.kind not in "iuf":
        raise ValueError("expected real amplitudes in (frame, channel) order")
    data = data.astype(np.float64, copy=False)
    if not np.all(np.isfinite(data)):
        raise ValueError("samples must be finite")
    width, step, fft = grid.window_frames, grid.hop_frames, grid.fft_frames
    if len(data) < width:
        raise ValueError(
            f"target of {len(data)} samples is shorter than window of {width} samples"
        )
    first = ((len(data) - width) % step) // 2
    frames = np.lib.stride_tricks.sliding_window_view(data, width, axis=0)[first::step]
    taper = grid.coefficients()
    energy = taper @ taper
    centre = np.average(np.arange(width), weights=taper**2)
    times = (first + np.arange(len(frames)) * step + centre) / grid.samplerate
    frequencies = np.arange(fft // 2 + 1, dtype=np.float64) * (grid.samplerate / fft)
    psd = np.empty((len(frames), len(frequencies), data.shape[1]))
    rows = max(1, _BLOCK_BYTES // (16 * len(frequencies) * data.shape[1]))
    normalized = taper / np.sqrt(grid.samplerate * energy)
    for start in range(0, len(frames), rows):
        block = frames[start : start + rows]
        coefficients = np.fft.rfft(block * normalized, n=fft, axis=-1)
        out = psd[start : start + rows].swapaxes(1, 2)
        np.abs(coefficients, out=out)
        np.square(out, out=out)
        # DC and (only for even FFT lengths) Nyquist have no negative partner.
        out[..., 1 : (fft + 1) // 2] *= 2
    return Spectrogram(grid, times, frequencies, psd)
