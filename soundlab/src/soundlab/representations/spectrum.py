"""Frequency distributions."""

from dataclasses import dataclass

from ._arrays import Array, readonly


@dataclass(frozen=True, eq=False)
class Spectrum:
    """Frequencies in Hz and mean PSD in (frequency, channel) order."""

    frequencies: Array
    psd: Array

    @property
    def frequencyaxis(self) -> int:
        """Index of the frequency axis in psd."""
        return 0

    @property
    def channelaxis(self) -> int:
        """Index of the channel axis in psd."""
        return 1

    def __post_init__(self) -> None:
        if (
            self.frequencies.ndim != 1
            or self.psd.ndim != 2
            or len(self.frequencies) != len(self.psd)
        ):
            raise ValueError("expected one frequency per PSD row")
        object.__setattr__(self, "frequencies", readonly(self.frequencies))
        object.__setattr__(self, "psd", readonly(self.psd))
