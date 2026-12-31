"""Parse geographic coordinates for the sidecar editor, in signed degrees."""

from __future__ import annotations

import math
import re

_SYMBOLS = str.maketrans({"′": "'", "’": "'", "″": '"', "”": '"', "º": "°", "−": "-"})
_NUMBER = r"(?:[0-9]+(?:[.,][0-9]+)?|\.[0-9]+)"
_DEGREES = re.compile(rf"({_NUMBER}(?:[eE][+-]?[0-9]+)?)\s*°?")
_PARTS = re.compile(
    r"([0-9]+)(?:\s*°\s*|\s+)"  # Whole degrees
    rf"({_NUMBER})"  # Minutes
    rf"""(?:(?:\s*'\s*|\s+)({_NUMBER})\s*"?|\s*'?)"""  # Optional seconds
)


def _normalise(text: str) -> str:
    text = text.strip()
    if len(text) > 256:
        raise ValueError("Paste only the coordinates")
    return text.translate(_SYMBOLS).upper()


def _hemisphere(text: str) -> str:
    if text.startswith(("N", "S", "E", "W")):
        return text[0]
    if text.endswith(("N", "S", "E", "W")):
        return text[-1]
    return ""


def coordinate(text: str, axis: str) -> float:
    """Parse a single angle. Only the smallest unit may have a fraction."""
    text = _normalise(text)
    hemisphere = _hemisphere(text)
    directions, limit = {"latitude": ("NS", 90), "longitude": ("EW", 180)}[axis]
    name = f"Location {axis}"
    if "\n" in text or "\r" in text:
        raise ValueError(f"{name} must be a single coordinate")
    if hemisphere:
        if hemisphere not in directions:
            raise ValueError(f"{name} requires {directions[0]} or {directions[1]}")
        text = (text[1:] if text.startswith(hemisphere) else text[:-1]).strip()
    sign = text[:1] if text.startswith(("+", "-")) else ""
    if sign and hemisphere and (sign == "-") != (hemisphere in ("S", "W")):
        raise ValueError(f"{name} sign conflicts with {hemisphere}")
    text = text[len(sign) :].strip()
    if match := _DEGREES.fullmatch(text):
        value = float(match[1].replace(",", "."))
    elif match := _PARTS.fullmatch(text):
        if match[3] and not match[2].isdigit():
            raise ValueError(f"{name} needs whole minutes when seconds are given")
        minutes = float(match[2].replace(",", "."))
        seconds = float((match[3] or "0").replace(",", "."))
        if minutes >= 60 or seconds >= 60:
            raise ValueError(f"{name} minutes and seconds must each be below 60")
        value = float(match[1]) + (minutes + seconds / 60) / 60
    else:
        raise ValueError(
            f"{name} must be decimal degrees or degrees and minutes with optional seconds"
        )
    if not math.isfinite(value) or value > limit:
        raise ValueError(f"{name} must be between −{limit}° and {limit}°")
    return -value if sign == "-" or hemisphere in ("S", "W") else value


def _pair(first: str, second: str) -> tuple[float, float]:
    """Accept longitude first only when the hemispheres identify both axes."""
    if _hemisphere(first) in ("E", "W") and _hemisphere(second) in ("N", "S"):
        first, second = second, first
    return coordinate(first, "latitude"), coordinate(second, "longitude")


def coordinate_pair(text: str) -> tuple[float, float]:
    """Parse latitude and longitude without guessing ambiguous comma boundaries."""
    text = _normalise(text)
    # Semicolons, line breaks and commas next to whitespace separate whole angles.
    parts = re.split(r"\s*(?:;|[\r\n]+|,(?=\s)|(?<=\s),)\s*", text)
    if len(parts) == 2:
        return _pair(*parts)
    if len(parts) == 1:
        # Never reinterpret a decimal comma in a single labelled coordinate
        # (e.g. N9,5) as a pair when pasted into the wrong field.
        if text.count(",") == 1:
            first, second = text.split(",")
            if (
                not re.search(r"[0-9],[0-9]", text)
                or ("." in text and len(text.split()) == 1)
                or (_hemisphere(first) and _hemisphere(second))
            ):
                return _pair(first, second)
        # With no delimiter, require two hemisphere labels or clearly separate
        # decimal degrees. Avoid treating invalid minutes as a second angle.
        for sep in re.finditer(r"\s+", text):
            first, second = text[: sep.start()], text[sep.end() :]
            if (_hemisphere(first) and _hemisphere(second)) or (
                first.endswith(("°", "'", '"')) and "°" in second
            ):
                try:
                    return _pair(first, second)
                except ValueError:
                    continue
        tokens = text.split()
        if len(tokens) == 2 and (
            tokens[1].startswith(("+", "-"))
            or re.fullmatch(r"[+-]?[0-9]*[.,][0-9]+", tokens[0])
        ):
            return _pair(*tokens)
    raise ValueError(
        "Paste latitude and longitude separated by a semicolon, e.g. 9.945375; -83.690903"
    )
