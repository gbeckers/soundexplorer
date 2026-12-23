"""Known landmarks for checking a browser, independent of its analysis code."""

from dataclasses import dataclass

import numpy as np

from sound import ArraySound

RATE = 48_000
FRAMES_PER_MS = RATE // 1000
TITLE = "Reference sound — 48 kHz, stereo"


@dataclass(frozen=True)
class Event:
    """Integer millisecond coordinates. A single sample has no stop time."""

    start_ms: int
    stop_ms: int | None = None
    tones: tuple[int, ...] = ()
    amplitude: float = 0.5
    channel: int | None = None
    sweep_to: int | None = None
    ramp_ms: int = 5

    @property
    def start(self) -> int:
        return self.start_ms * FRAMES_PER_MS

    @property
    def stop(self) -> int:
        if self.stop_ms is None:
            return self.start + 1
        return self.stop_ms * FRAMES_PER_MS


TRAIN = tuple(Event(6000 + i * 100, amplitude=0.5 * (-1) ** i) for i in range(10))

EVENTS = (
    Event(500),
    Event(600, 900, (1050,)),
    Event(1000, 2000, (1000,), ramp_ms=0),
    Event(2000, 3000, (6000,)),
    Event(3000, 4000, (18000,)),
    Event(4000, 5000, (1000, 2000, 4000, 8000, 16000), 0.1),
    Event(5000, 6000, (2000,), sweep_to=18000),
    *TRAIN,
    *(
        Event(7000 + i * 250, 7200 + i * 250, (3000,), amplitude)
        for i, amplitude in enumerate((0.5, 0.05, 0.005, 0.0005))
    ),
    Event(8000, 9000, (4000, 4200), 0.25),
    Event(9000, 9500, (2000,), channel=0),
    Event(9000, 9500, (8000,), channel=1),
    Event(9750, channel=0),
    Event(9751, channel=1),
)


class ReferenceSound(ArraySound):
    """Ten seconds of stereo audio with known sample, time and frequency landmarks."""

    def __init__(self) -> None:
        audio = np.zeros((10 * RATE, 2), dtype=np.float32)
        for event in EVENTS:
            if event.stop_ms is None:
                signal = np.array([event.amplitude])
            else:
                n = event.stop - event.start
                t = np.arange(n) / RATE
                signal = np.zeros(n)
                for frequency in event.tones:
                    cycles = frequency * t
                    if event.sweep_to is not None:
                        # Integrate instantaneous frequency for the phase in cycles.
                        slope = (event.sweep_to - frequency) / (n / RATE)
                        cycles += 0.5 * slope * t**2
                    signal += event.amplitude * np.cos(2 * np.pi * cycles)
                length = event.ramp_ms * FRAMES_PER_MS
                if length:
                    ramp = np.sin(np.arange(length) * np.pi / (2 * length)) ** 2
                    signal[:length] *= ramp
                    signal[-length:] *= ramp[::-1]
            target = audio[event.start : event.stop]
            if event.channel is None:
                target[:] = signal[:, None]
            else:
                target[:, event.channel] = signal
        super().__init__(audio, samplerate=RATE)
