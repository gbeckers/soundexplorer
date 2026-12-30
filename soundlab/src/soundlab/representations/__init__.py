"""Analytical representations of finite acoustic events."""

from .contour import Contour, peak_frequency
from .envelope import AmplitudeEnvelope, amplitude_envelope
from .pulses import PulseCandidate, Pulses, detect_pulses
from .spectrogram import (
    Spectrogram,
    SpectrogramGrid,
    SpectrogramSettings,
    spectrogram,
    spectrogram_from_frames,
)
from .spectrum import Spectrum

__all__ = [
    "AmplitudeEnvelope",
    "Contour",
    "PulseCandidate",
    "Pulses",
    "Spectrogram",
    "SpectrogramGrid",
    "SpectrogramSettings",
    "Spectrum",
    "amplitude_envelope",
    "detect_pulses",
    "peak_frequency",
    "spectrogram",
    "spectrogram_from_frames",
]
