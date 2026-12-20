"""An analysis interval, the audio around it and its source coordinates."""

from __future__ import annotations

import operator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

import numpy as np

import sound as audio
from sound import Annotation, Sound, file_samplerate


def _frame(value: int, name: str) -> int:
    if isinstance(value, (bool, np.bool_)):
        raise TypeError(f"{name} must be an integer frame count")
    try:
        return operator.index(value)
    except TypeError as exc:
        raise TypeError(f"{name} must be an integer frame count") from exc


def _bounds(sound: Sound, start: int, stop: int) -> tuple[int, int]:
    if not hasattr(audio, "SoundSlice"):
        raise RuntimeError(
            "Episode requires a version of sound with Sound.slice_frames() and Sound.materialize()"
        )
    start = _frame(start, "start")
    stop = _frame(stop, "stop")
    if not 0 <= start < stop <= sound.nframes:
        raise ValueError(f"target must satisfy 0 <= start < stop <= {sound.nframes}")
    return start, stop


@dataclass(frozen=True)
class EpisodeOrigin:
    """Coordinates of an episode's audio in the original logical recording.

    source_path is the recording description path, if known. start_frame
    is the position of local frame zero, including any left margin.
    file_samplerate is the nominal rate in Hz for external annotation times.
    This record holds no audio reader and does not verify file identity.
    """

    source_path: Path | None
    start_frame: int
    file_samplerate: float

    @classmethod
    def _of(cls, sound: Sound) -> Self:
        offset = 0
        if isinstance(sound, audio.SoundSlice):
            offset = sound.start_frame
            sound = sound.source
        return cls(sound.source_path, offset, file_samplerate(sound))


@dataclass(frozen=True, init=False)
class Episode:
    """A nonempty target interval and its available audio context.

    The supplied sound includes margins. Start and stop are local integer
    frame boundaries of the target, with an exclusive stop. By default the
    target spans the entire sound. Keep borrowed recordings open until
    finished or call materialize() first.

    The origin records the source coordinates of the supplied audio. The
    original channel order, frequency content, coverage and calibration are
    retained. No samples are read during construction.
    """

    sound: Sound
    start: int
    stop: int
    origin: EpisodeOrigin = field(init=False)

    def __init__(self, sound: Sound, start: int = 0, stop: int | None = None) -> None:
        start, stop = _bounds(sound, start, sound.nframes if stop is None else stop)
        object.__setattr__(self, "sound", sound)
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "stop", stop)
        object.__setattr__(self, "origin", EpisodeOrigin._of(sound))

    @classmethod
    def from_recording(
        cls,
        recording: Sound,
        start: int,
        stop: int,
        *,
        margin: int | tuple[int, int] = 0,
    ) -> Self:
        """Borrow a target plus surrounding frames from the supplied recording.

        Give one nonnegative margin for both sides or a pair (left, right).
        Only margins are clipped at the supplied recording's boundaries.
        Gaps remain part of the timeline.
        """
        start, stop = _bounds(recording, start, stop)
        if isinstance(margin, tuple):
            if len(margin) != 2:
                raise ValueError("margin needs a pair of frame counts")
            left, right = margin
        else:
            left = right = margin
        left = _frame(left, "left margin")
        right = _frame(right, "right margin")
        if left < 0 or right < 0:
            raise ValueError("margins must be nonnegative")
        first = max(0, start - left)
        end = min(recording.nframes, stop + right)
        return cls(recording.slice_frames(first, end), start - first, stop - first)

    @classmethod
    def from_annotation(
        cls,
        recording: Sound,
        annotation: Annotation,
        *,
        margin: int | tuple[int, int] = 0,
    ) -> Self:
        """Use only the annotation's time interval, local to the supplied recording.

        Points have no duration and are rejected. The caller is responsible
        for checking that the annotation belongs to the recording.
        """
        if annotation.stop is None:
            raise ValueError("a point annotation has no target interval")
        return cls.from_recording(
            recording, annotation.start, annotation.stop, margin=margin
        )

    def materialize(self) -> Self:
        """Copy the target and margins into memory and retain their original coordinates."""
        copy = type(self)(self.sound.materialize(), self.start, self.stop)
        # ArraySound intentionally has no link to its parent or its file clock.
        object.__setattr__(copy, "origin", self.origin)
        return copy

    @property
    def target(self) -> audio.SoundSlice:
        """Borrow only the target audio, with local frame zero at the target start."""
        return self.sound.slice_frames(self.start, self.stop)

    @property
    def nframes(self) -> int:
        """Number of frames in the target."""
        return self.stop - self.start

    @property
    def samplerate(self) -> float:
        """Effective sampling frequency in Hz."""
        return self.sound.samplerate

    @property
    def duration(self) -> float:
        """Physical duration of the target in seconds, including any gaps."""
        return self.nframes / self.samplerate

    @property
    def nchannels(self) -> int:
        """Number of channels in the supplied sound."""
        return self.sound.nchannels

    @property
    def left_margin(self) -> int:
        """Actual number of frames preceding the target."""
        return self.start

    @property
    def right_margin(self) -> int:
        """Actual number of frames following the target."""
        return self.sound.nframes - self.stop

    @property
    def source_start(self) -> int:
        """First target frame on the original timeline."""
        return self.origin.start_frame + self.start

    @property
    def source_stop(self) -> int:
        """Exclusive target stop on the original timeline."""
        return self.origin.start_frame + self.stop

    @property
    def target_complete(self) -> bool:
        """Whether every target frame is covered, independent of gap fill."""
        return any(
            e.start <= self.start and self.stop <= e.stop for e in self.sound.coverage
        )

    @property
    def complete(self) -> bool:
        """Whether the target and both actual margins are fully covered."""
        return self.sound.coverage == (audio.Extent(0, self.sound.nframes),)
