"""Turn scan snapshots into calibrated display images for all visible channels."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PySide6.QtGui import QColor, QImage

from sound import Sound

from .overview import OverviewRequest, OverviewResult


@dataclass(frozen=True)
class _Colormap:
    """Colours for levels from the lowest to the highest."""

    label: str
    colors: np.ndarray  # 256 of them, as 0xFFRRGGBB
    gap: int  # where nothing was recorded
    ink: QColor  # what can be read on the lowest colour


def _colormap(label: str, gap: int, *anchors: tuple[int, int, int]) -> _Colormap:
    """A colormap through ``anchors``, which are evenly spaced."""
    points = np.array(anchors, dtype=float)
    at = np.linspace(0, len(points) - 1, 256)
    r, g, b = (
        np.interp(at, np.arange(len(points)), points[:, i]).astype(np.uint32)
        for i in range(3)
    )
    dark = sum(anchors[0]) < 384
    return _Colormap(
        label,
        np.uint32(0xFF000000) | (r << 16) | (g << 8) | b,
        gap,
        QColor(255, 255, 255) if dark else QColor(0, 0, 0),
    )


# Reserved display colours outside the power scales.
_PENDING = 0xFF485B72
_NO_WINDOW = 0xFF397875

# The first is the default. A gap must not look like any level.
_COLORMAPS = {
    "magma": _colormap(
        "Magma",
        0xFF3A3A3A,
        (0, 0, 4),
        (28, 16, 68),
        (79, 18, 123),
        (129, 37, 129),
        (181, 54, 122),
        (229, 80, 100),
        (251, 135, 97),
        (254, 194, 135),
        (252, 253, 191),
    ),
    "inferno": _colormap(
        "Inferno",
        0xFF3A3A3A,
        (0, 0, 4),
        (31, 12, 72),
        (85, 15, 109),
        (136, 34, 106),
        (186, 54, 85),
        (227, 89, 51),
        (249, 140, 10),
        (249, 201, 50),
        (252, 255, 164),
    ),
    "viridis": _colormap(
        "Viridis",
        0xFF3A3A3A,
        (68, 1, 84),
        (71, 44, 122),
        (59, 81, 139),
        (44, 113, 142),
        (33, 144, 141),
        (39, 173, 129),
        (92, 200, 99),
        (170, 220, 50),
        (253, 231, 37),
    ),
    "grey": _colormap("Grey on white", 0xFFB9CDE0, (255, 255, 255), (0, 0, 0)),
    "grey_r": _colormap("Grey on black", 0xFF2B4257, (0, 0, 0), (255, 255, 255)),
}


def colormap_colors(name: str) -> np.ndarray:
    """The 256 colours of the colormap ``name``, lowest level first, as
    ``0xAARRGGBB`` numbers: for a picture drawn as the spectrogram is.

    ``name`` is what :attr:`ViewSettings.colormap` holds.
    """
    return _COLORMAPS[name].colors


@dataclass(frozen=True)
class ViewSettings:
    """How a recording is shown and played.

    Everything the user can set that is not a matter of which sound, channel
    or stretch of time is looked at; :class:`BrowserPanel` keeps these between
    sessions under the names of the fields, except for the window length,
    which it stores in milliseconds. A :class:`SpectrogramView` makes
    its picture by them; those that begin with ``play`` are for the panel.
    """

    #: Frames in a window.
    nfft: int = 1024
    #: How many times its length a window is made with zeros.
    padding: int = 1
    #: What a pixel shows of the windows read for it: ``"mean"`` or ``"max"``.
    statistic: str = "mean"
    #: A key of ``_COLORMAPS``.
    colormap: str = "magma"
    #: Whether the highest colour is the highest level in view, with the
    #: lowest ``db_range`` below it. Otherwise the colours run from ``db_low``
    #: to ``db_high``, in decibels relative to a full-scale sine, and mean the
    #: same wherever one looks.
    auto_levels: bool = True
    db_range: int = 70
    db_high: int = 0
    db_low: int = -90
    #: The same for channels that say what they measured, with a scale and a
    #: unit: there the levels are relative to what :class:`_Calibration` says.
    db_high_calibrated: int = 100
    db_low_calibrated: int = 0
    #: Whether a bar of a round duration lies over the spectrogram.
    scale_bar: bool = True
    #: Whether what is selected is described and measured under the picture.
    selection_info: bool = True
    #: Whether its times and frequencies are written at the selection.
    selection_labels: bool = True
    #: Whether to follow time across waveforms and spectrograms and show
    #: each visible channel’s level at the same time and frequency.
    guides: bool = False
    #: Whether the annotations of the recording are drawn in the spectrogram.
    annotations: bool = True
    #: How many times as fast as it was recorded a sound is played.
    play_speed: float = 1.0
    #: Decibels by which it is made louder.
    play_gain: int = 0
    #: Whether only the selected frequencies are heard.
    play_filtered: bool = True
    #: Whether two of the channels shown are played, left and right.
    play_stereo: bool = False
    #: Built-in overview mode. An explicitly supplied provider takes precedence.
    overview: str = "progressive"


# The settings that change the colours of a picture, but not what is read.
_COLOURING = (
    "statistic",
    "colormap",
    "auto_levels",
    "db_range",
    "db_high",
    "db_low",
    "db_high_calibrated",
    "db_low_calibrated",
)


@dataclass(frozen=True)
class _Calibration:
    """What the samples of a channel stand for, for levels of what it measured.

    A channel can say so with a scale and a unit: a full-scale sample is
    ``scale`` of ``unit``. Levels are then relative to ``reference``: 20 µPa,
    the reference for sound in air, if the unit is Pa, and 1 of the unit
    otherwise, as an effective (RMS) value.
    """

    scale: float
    unit: str
    #: What a level is relative to, as it is written: ``"20 µPa"``.
    reference: str
    #: Decibels to add to a level relative to a full-scale sine.
    offset: float

    def amount(self, sample: float) -> str:
        """A full-scale-normalized sample as what it measured: ``"0.98 Pa"``."""
        return f"{sample * self.scale:.3g} {self.unit}"


def _calibration(sound: Sound | None, channel: int) -> _Calibration | None:
    """The calibration of a channel of ``sound``, if it states one."""
    if sound is None or not 0 <= channel < sound.nchannels:
        return None
    described = sound.channels[channel]
    scale, unit = described.scale, (described.unit or "").strip()
    if not scale or not unit or not math.isfinite(scale):
        return None
    value, reference = (20e-6, "20 µPa") if unit == "Pa" else (1.0, f"1 {unit}")
    # A full-scale sine is as large as the scale, and 1/√2 of that RMS.
    offset = 20 * math.log10(abs(scale) / math.sqrt(2) / value)
    return _Calibration(abs(scale), unit, reference, offset)


@dataclass
class _Picture:
    """A rendered scan of one channel, and the frames it shows."""

    image: QImage
    pixels: np.ndarray  # what the image is a view on
    bin_hz: float
    start: float
    stop: float
    low: np.ndarray
    high: np.ndarray
    amplitude: float
    #: Decibels re a full-scale sine of each column and frequency bin, the
    #: lowest bin first, and the columns in which nothing was recorded.
    level: np.ndarray
    gap: np.ndarray
    available: np.ndarray
    waveform_available: np.ndarray
    # Column supplying each displayed spectrum and its pointer reading.
    spectrum_source: np.ndarray | None
    visited: np.ndarray
    samples: np.ndarray | None


def _spectrum_cells(
    request: OverviewRequest, hop: int, have: np.ndarray, visited: np.ndarray
) -> np.ndarray:
    """Map display columns to their source columns on the fixed grid.

    At this zoom there is at most one centre per column. Assign pixel
    midpoints to the nearest centre, breaking ties towards the later one.
    Stop at view boundaries, gaps and the uninspected part of a preview.
    """
    edges = request.edges
    midpoints = (edges[:-1] + edges[1:]) / 2
    phase = (request.nfft % 2) * 0.5
    centres = np.floor((midpoints - phase) / hop + 0.5) * hop + phase
    source = np.searchsorted(edges, centres, side="right") - 1
    inside = (source >= 0) & (source < request.width)
    source = source.clip(0, request.width - 1)
    draw = inside & visited & ~have & have[source]
    # Both positions must lie in the same contiguous extent.
    starts = [e.start for e in request.coverage]
    ends = [e.stop for e in request.coverage]
    begun = np.searchsorted(starts, np.minimum(midpoints, centres), side="right")
    ended = np.searchsorted(ends, np.maximum(midpoints, centres), side="right")
    draw &= begun > ended
    return np.where(draw, source, np.arange(request.width))


def paint_pictures(
    request: OverviewRequest,
    result: OverviewResult,
    settings: ViewSettings,
    low: float,
    high: float,
    hop_frames: int | None = None,
    samples: np.ndarray | None = None,
) -> dict[int, _Picture]:
    """A picture of each channel of the request, all to the same scale."""
    result.validate(request)
    snaps = result.channels
    gap = request.gap_columns()
    visited = np.asarray(result.visited, dtype=bool)
    have = ~gap & visited & (result.count > 0)
    waveform = (
        have
        if result.sample_count is None
        else ~gap & visited & (result.sample_count > 0)
    )
    missing = ~have & ~gap
    spectrum_source = None
    if hop_frames and request.stop - request.start < hop_frames * request.width:
        spectrum_source = _spectrum_cells(request, hop_frames, have, visited)

    powers = [s.peak if settings.statistic == "max" else s.mean for s in snaps]
    levels = []
    for power in powers:
        # Exclude placeholders from both the level scale and the readout.
        level = 10.0 * np.log10(np.maximum(np.where(have[:, None], power, 0), 1e-20))
        levels.append(level)
    # Channels are to one scale with those that measure the same: those
    # with the same reference by what they measured, the others by what
    # the recording can hold.
    calibrations = [_calibration(request.sound, c) for c in request.channels]
    offsets = [c.offset if c else 0.0 for c in calibrations]
    scales = [c.scale if c else 1.0 for c in calibrations]
    groups = [c.reference if c else None for c in calibrations]
    # Include bins whose half-bin cells overlap the visible frequency band.
    # An odd transform has no Nyquist bin.
    nbins = levels[0].shape[1]
    bin_hz = request.sound.samplerate / (request.nfft * request.padding)
    first = min(math.floor(low / bin_hz + 0.5), nbins - 1)
    last = min(math.ceil(high / bin_hz + 0.5), nbins)
    highest = [float(level[have, first:last].max(initial=-200.0)) for level in levels]
    largest = [
        float(
            max(
                np.abs(snap.low[waveform]).max(initial=0),
                np.abs(snap.high[waveform]).max(initial=0),
                1e-9,
            )
        )
        for snap in snaps
    ]
    if samples is not None:
        largest = np.fmax.reduce(np.abs(samples), axis=0, initial=1e-9).tolist()
    bounds, amplitudes = {}, {}
    for group in set(groups):
        members = [i for i, g in enumerate(groups) if g == group]
        if settings.auto_levels:
            ceiling = max(highest[i] + offsets[i] for i in members)
            floor = ceiling - settings.db_range
        elif group is None:
            ceiling = float(settings.db_high)
            floor = min(float(settings.db_low), ceiling - 1.0)
        else:
            ceiling = float(settings.db_high_calibrated)
            floor = min(float(settings.db_low_calibrated), ceiling - 1.0)
        bounds[group] = (floor, ceiling)
        amplitudes[group] = max(largest[i] * scales[i] for i in members)
    colormap = _COLORMAPS[settings.colormap]
    pictures = {}
    for i, (channel, snap, level) in enumerate(
        zip(request.channels, snaps, levels, strict=True)
    ):
        floor, ceiling = bounds[groups[i]]
        floor, ceiling = floor - offsets[i], ceiling - offsets[i]
        amplitude = amplitudes[groups[i]] / scales[i]
        scaled = (level - floor) * (255.0 / (ceiling - floor))
        index = np.clip(scaled, 0, 255).astype(np.uint8)
        pixels = colormap.colors[index]
        # Following the view would otherwise map an entirely silent view
        # to the highest colour because every bin has the same dB floor.
        if settings.auto_levels:
            pixels[powers[i] == 0] = colormap.colors[0]
        pixels[gap] = colormap.gap
        pixels[missing & ~visited] = _PENDING
        pixels[missing & visited] = _NO_WINDOW
        if spectrum_source is not None:
            pixels = pixels[spectrum_source]
        pixels = np.ascontiguousarray(pixels.T[::-1])  # highest bin first
        height, width = pixels.shape
        image = QImage(
            pixels.data, width, height, 4 * width, QImage.Format.Format_RGB32
        )
        pictures[channel] = _Picture(
            image,
            pixels,
            bin_hz,
            request.start,
            request.stop,
            np.where(waveform, snap.low, 0),
            np.where(waveform, snap.high, 0),
            amplitude,
            level.astype(np.float32),
            gap,
            have,
            waveform,
            spectrum_source,
            visited,
            None if samples is None else samples[:, i],
        )
    return pictures
