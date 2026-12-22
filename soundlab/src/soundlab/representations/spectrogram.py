"""Centred, full-window power spectral densities of finite targets."""

from __future__ import annotations

import math
import operator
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


def _frames(value: int, name: str) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise TypeError(f"{name} must be an integer frame count")
    try:
        return operator.index(value)
    except TypeError as exc:
        raise TypeError(f"{name} must be an integer frame count") from exc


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
    """Resolved rate, taper name or explicit coefficient tuple, and sample counts."""

    samplerate: float
    window: str | tuple[float, ...]
    window_frames: int
    hop_frames: int
    fft_frames: int

    def coefficients(self) -> Array:
        """Return the unscaled taper. Gaussian duration is its full physical length."""
        n = self.window_frames
        if isinstance(self.window, tuple):
            return np.asarray(self.window, dtype=np.float64)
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

    @property
    def timeaxis(self) -> int:
        """Index of the time axis in psd."""
        return 0

    @property
    def frequencyaxis(self) -> int:
        """Index of the frequency axis in psd."""
        return 1

    @property
    def channelaxis(self) -> int:
        """Index of the channel axis in psd."""
        return 2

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
        return Spectrum(self.frequencies, self.psd.mean(axis=self.timeaxis))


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


def spectrogram_from_frames(
    samples: ArrayLike,
    samplerate: float,
    *,
    window: ArrayLike,
    hop_frames: int,
    fft_frames: int,
) -> Spectrogram:
    """Compute a one-sided PSD using an explicit taper and exact frame counts.

    Supply real amplitudes and the effective sample rate in Hz as for
    spectrogram(). The window is a finite, nonzero vector of at least four
    coefficients. The hop ranges from one sample to the window length.
    The FFT length may be odd or even and must cover the entire window.
    Window times use the energy centre of the supplied coefficients.
    """
    rate = _positive(samplerate, "samplerate")
    hop = _frames(hop_frames, "hop_frames")
    fft = _frames(fft_frames, "fft_frames")
    taper = np.asarray(window)
    if taper.ndim != 1 or taper.dtype.kind not in "iuf":
        raise ValueError("window must be a vector of real coefficients")
    taper = taper.astype(np.float64, copy=False)
    width = len(taper)
    if width < 4:
        raise ValueError("window must span at least four samples")
    if not np.all(np.isfinite(taper)) or not np.any(taper):
        raise ValueError("window must be finite and have nonzero energy")
    if not 1 <= hop <= width:
        raise ValueError("hop_frames must be between one and the window length")
    if fft < width:
        raise ValueError("fft_frames must be at least the window length")
    grid = SpectrogramGrid(rate, tuple(taper.tolist()), width, hop, fft)
    return _transform(samples, grid)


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
    if isinstance(grid.window, tuple):
        # A common power of two cancels from the PSD and energy centre.
        # Scale before squaring to handle very large or small coefficients.
        _, exponent = np.frexp(np.max(np.abs(taper)))
        taper = np.ldexp(taper, -exponent)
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
