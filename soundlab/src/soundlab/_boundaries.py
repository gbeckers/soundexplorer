"""Soundlab's versioned annotation extension. No GUI or audio processing."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from sound import Annotation, AnnotationFile

from ._snapsettings import SnapSettings


def _number(value: object, name: str) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a finite number")


def _version(value: object, name: str) -> None:
    if type(value) is not int or value != 1:
        raise ValueError(f"unsupported {name} version: {value!r}")


def _fields(data: Any, required: set[str], optional: tuple[str, ...] = ()) -> None:
    if not isinstance(data, Mapping):
        raise ValueError("expected an object in the soundlab extension")
    if missing := required - data.keys():
        raise ValueError(f"missing soundlab fields: {sorted(missing)}")
    if unknown := data.keys() - required - set(optional):
        raise ValueError(f"unknown soundlab fields: {sorted(unknown)}")


@dataclass(frozen=True)
class Box:
    """A half-open frame interval, fractional frequency band and zero-based channel."""

    start: int
    stop: int
    low: float | None = None
    high: float | None = None
    channel: int | None = None

    def __post_init__(self) -> None:
        if (
            type(self.start) is not int
            or type(self.stop) is not int
            or not 0 <= self.start < self.stop
        ):
            raise ValueError("a box needs integer frames with 0 <= start < stop")
        if self.channel is not None and (
            type(self.channel) is not int or self.channel < 0
        ):
            raise ValueError("a channel must be a nonnegative integer")
        if self.low is not None or self.high is not None:
            _number(self.low, "low")
            _number(self.high, "high")
            if (
                self.low is None
                or self.high is None
                or not 0 <= self.low < self.high <= 0.5
            ):
                raise ValueError("a band needs 0 <= low < high <= 0.5")

    @classmethod
    def of(cls, annotation: Annotation) -> Box:
        """Take only the coordinates of an interval."""
        if annotation.stop is None:
            raise ValueError("a point cannot be used as a search interval")
        return cls(
            annotation.start,
            annotation.stop,
            annotation.low,
            annotation.high,
            annotation.channel,
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "start_frame": self.start,
            "stop_frame": self.stop,
            "low": self.low,
            "high": self.high,
            "channel": self.channel,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Box:
        _fields(data, {"start_frame", "stop_frame", "low", "high", "channel"})
        return cls(
            data["start_frame"],
            data["stop_frame"],
            data["low"],
            data["high"],
            data["channel"],
        )


@dataclass(frozen=True)
class Background:
    """Saved band level in dB and, for measured noise, the exact region used."""

    method: str
    level_db: float
    annotation_id: str | None = None
    region: Box | None = None
    margin: float | None = None
    outside: tuple[Box, ...] = ()

    def __post_init__(self) -> None:
        _number(self.level_db, "level_db")
        if self.method not in (
            "annotation",
            "fixed",
            "margins",
            "song_margins",
            "reference",
            "outside",
        ):
            raise ValueError(f"unknown background method: {self.method!r}")
        if self.annotation_id is not None and (
            not isinstance(self.annotation_id, str) or not self.annotation_id.strip()
        ):
            raise ValueError("a background reference needs a nonempty ID")
        if self.method != "song_margins" and self.margin is not None:
            raise ValueError("unexpected song margin")
        if self.method != "outside" and self.outside:
            raise ValueError("unexpected outside intervals")
        if self.method == "song_margins":
            _number(self.margin, "song margin")
            if (
                self.margin is None
                or not 0 < self.margin < 0.5
                or not isinstance(self.region, Box)
                or self.annotation_id is not None
            ):
                raise ValueError(
                    "song margins require a rough box and a margin fraction"
                )
        elif self.method == "outside":
            if (
                self.annotation_id is not None
                or self.region is not None
                or not isinstance(self.outside, tuple)
                or not 1 <= len(self.outside) <= 2
                or not all(isinstance(b, Box) for b in self.outside)
            ):
                raise ValueError("outside background requires one or two intervals")
        elif self.method == "reference":
            if self.annotation_id is not None or not isinstance(self.region, Box):
                raise ValueError("a song reference requires a region without an ID")
        elif self.method == "annotation":
            if self.annotation_id is None or not isinstance(self.region, Box):
                raise ValueError("an annotation background needs an ID and region")
        elif self.region is not None or (
            self.method == "margins" and self.annotation_id is not None
        ):
            raise ValueError("unexpected background coordinates or reference")

    def as_dict(self) -> dict[str, Any]:
        data = {"method": self.method, "level_db": self.level_db}
        if self.annotation_id is not None:
            data["annotation_id"] = self.annotation_id
        if self.margin is not None:
            data["margin"] = self.margin
        if self.outside:
            data["outside"] = [box.as_dict() for box in self.outside]
        if self.region is not None:
            data.update(self.region.as_dict())
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Background:
        if not isinstance(data, Mapping):
            raise ValueError("background must be an object")
        fields = dict(data)
        method = fields.pop("method", None)
        level = fields.pop("level_db", None)
        reference = fields.pop("annotation_id", None)
        margin = fields.pop("margin", None) if method == "song_margins" else None
        outside = fields.pop("outside", []) if method == "outside" else []
        if not isinstance(outside, list):
            raise ValueError("outside background must be a list")
        return cls(
            method,
            level,
            reference,
            Box.from_dict(fields) if fields else None,
            margin,
            tuple(Box.from_dict(b) for b in outside),
        )


def _extension(item: Annotation | AnnotationFile) -> dict[str, Any]:
    extension = item.extensions.get("soundlab", {"version": 1})
    _version(extension.get("version"), "soundlab extension")
    return dict(extension)


def _settings(data: Mapping[str, Any]) -> SnapSettings:
    _fields(data, set(SnapSettings().as_dict()))
    return SnapSettings.from_dict(data)


def _settings_key(level: str) -> str:
    if level == "song":
        return "song_snap_settings"
    if level == "syllable":
        return "snap_settings"
    raise ValueError("settings level must be song or syllable")


def snap_settings(
    document: AnnotationFile, *, level: str = "syllable"
) -> SnapSettings | None:
    """Recording defaults for a level. Existing snap_settings apply to syllables."""
    extension = _extension(document)
    key = _settings_key(level)
    return _settings(extension[key]) if key in extension else None


def with_snap_settings(
    document: AnnotationFile, settings: SnapSettings | None, *, level: str = "syllable"
) -> AnnotationFile:
    """Update or clear one level's defaults without changing the other."""
    extension = _extension(document)
    key = _settings_key(level)
    if settings is None:
        extension.pop(key, None)
    else:
        extension[key] = settings.as_dict()
    extensions = dict(document.extensions)
    if set(extension) == {"version"}:
        extensions.pop("soundlab", None)
    else:
        extensions["soundlab"] = extension
    return replace(document, extensions=extensions)


@dataclass(frozen=True)
class BoundaryInfo:
    """How an interval was placed. Manual edits keep one previous automated result."""

    method: str
    result: Box
    method_version: int | None = None
    samplerate: float | None = None
    rough: Box | None = None
    settings: SnapSettings | None = None
    background: Background | None = None
    open_start: bool = False
    open_stop: bool = False
    previous: BoundaryInfo | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.result, Box):
            raise ValueError("a boundary result must be a box")
        if type(self.open_start) is not bool or type(self.open_stop) is not bool:
            raise ValueError("open_start and open_stop must be booleans")
        if self.method == "manual":
            if self.previous is not None and (
                not isinstance(self.previous, BoundaryInfo)
                or self.previous.method == "manual"
            ):
                raise ValueError("previous must be an automated result")
            if (
                self.open_start
                or self.open_stop
                or any(
                    v is not None
                    for v in (
                        self.method_version,
                        self.samplerate,
                        self.rough,
                        self.settings,
                        self.background,
                    )
                )
            ):
                raise ValueError("manual boundaries cannot have automatic settings")
            return
        if self.method not in ("snap", "split") or self.previous is not None:
            raise ValueError(f"invalid boundary method or history: {self.method!r}")
        _version(self.method_version, self.method)
        _number(self.samplerate, "samplerate")
        if self.samplerate is None or self.samplerate <= 0:
            raise ValueError("samplerate must be positive")
        if (
            not isinstance(self.rough, Box)
            or not isinstance(self.settings, SnapSettings)
            or not isinstance(self.background, Background)
        ):
            raise ValueError(
                "automatic boundaries need a rough box, settings and background"
            )
        if self.result.start < self.rough.start or self.result.stop > self.rough.stop:
            raise ValueError("boundary result outside the rough box")
        for region in self.background.outside:
            if region.start < self.rough.stop and region.stop > self.rough.start:
                raise ValueError("outside background overlaps the search interval")
        regions = self.background.outside
        if self.background.region is not None:
            regions = (self.background.region,)
        for region in regions:
            if (region.low, region.high, region.channel) != (
                self.rough.low,
                self.rough.high,
                self.rough.channel,
            ):
                raise ValueError("background must use the search band and channel")

    def as_dict(self) -> dict[str, Any]:
        """Encode current boundaries. The annotation itself supplies the result."""
        if self.method == "manual":
            data: dict[str, Any] = {"method": "manual"}
            if self.previous is not None:
                data["previous"] = {
                    **self.previous.as_dict(),
                    "result": self.previous.result.as_dict(),
                }
            return data
        assert self.rough and self.settings and self.background
        return {
            "method": self.method,
            "method_version": self.method_version,
            "samplerate": self.samplerate,
            "rough": self.rough.as_dict(),
            "settings": self.settings.as_dict(),
            "background": self.background.as_dict(),
            "open_start": self.open_start,
            "open_stop": self.open_stop,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], result: Box) -> BoundaryInfo:
        if not isinstance(data, Mapping):
            raise ValueError("boundaries must be an object")
        if data.get("method") == "manual":
            _fields(data, {"method"}, ("previous",))
            previous = None
            if "previous" in data:
                saved = data["previous"]
                if (
                    not isinstance(saved, Mapping)
                    or "result" not in saved
                    or saved.get("method") == "manual"
                ):
                    raise ValueError("previous needs an automated result")
                fields = dict(saved)
                saved_result = Box.from_dict(fields.pop("result"))
                previous = cls.from_dict(fields, saved_result)
            return cls("manual", result, previous=previous)
        _fields(
            data,
            {
                "method",
                "method_version",
                "rough",
                "settings",
                "background",
                "samplerate",
                "open_start",
                "open_stop",
            },
        )
        return cls(
            data["method"],
            result,
            data["method_version"],
            data["samplerate"],
            Box.from_dict(data["rough"]),
            _settings(data["settings"]),
            Background.from_dict(data["background"]),
            data["open_start"],
            data["open_stop"],
        )


def boundary_info(annotation: Annotation) -> BoundaryInfo | None:
    """Read an interval's provenance. Absence means its origin is unknown."""
    extension = _extension(annotation)
    if "boundaries" not in extension:
        return None
    return BoundaryInfo.from_dict(extension["boundaries"], Box.of(annotation))


def with_boundaries(annotation: Annotation, info: BoundaryInfo) -> Annotation:
    """Apply a result to the same event, preserving its ID and unrelated metadata."""
    extension = _extension(annotation)
    extension["boundaries"] = info.as_dict()
    box = info.result
    return replace(
        annotation,
        start=box.start,
        stop=box.stop,
        low=box.low,
        high=box.high,
        channel=box.channel,
        extensions={**annotation.extensions, "soundlab": extension},
    )


def manual(annotation: Annotation, start: int, stop: int) -> Annotation:
    """Place an interval by hand, keeping the last automatic result across edits."""
    return _manual_box(annotation, replace(Box.of(annotation), start=start, stop=stop))


def _manual_box(annotation: Annotation, result: Box) -> Annotation:
    """Place time and frequency edges together, retaining one automatic estimate."""
    previous = boundary_info(annotation)
    if previous is not None and previous.method == "manual":
        previous = previous.previous
    return with_boundaries(
        annotation, BoundaryInfo("manual", result, previous=previous)
    )
