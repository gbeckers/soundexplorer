"""Song segmentation and review decisions, independent of the desktop UI."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Any

import numpy as np

from sound import Annotation, Sound

from ._boundaries import Background, Box, _extension, _fields, _number, boundary_info
from ._edges import _background, _box_level, _floor, _NoiseTooShort, _split_annotations
from ._snapsettings import SnapSettings

_KEY = "segmentation_review"


def songs(items: Sequence[Annotation]) -> list[Annotation]:
    return sorted(
        (a for a in items if a.level == "song" and a.stop is not None),
        key=lambda a: (a.start, a.stop or a.start, a.id),
    )


def children(song: Annotation, items: Sequence[Annotation]) -> list[Annotation]:
    """Only explicit links determine membership, even when songs overlap."""
    return sorted(
        (
            a
            for a in items
            if a.parent == song.id and a.level == "syllable" and a.stop is not None
        ),
        key=lambda a: (a.start, a.stop or a.start, a.id),
    )


def decision(song: Annotation) -> dict[str, Any] | None:
    """Validate the saved snapshot independently of the current children."""
    extension = _extension(song)
    if _KEY not in extension:
        return None
    data = extension[_KEY]
    _fields(
        data, {"decision", "samplerate", "song", "syllables"}, ("reason", "reviewer")
    )
    if song.level != "song" or song.stop is None:
        raise ValueError("only a song interval can have a segmentation review")
    if data["decision"] not in ("reviewed", "excluded"):
        raise ValueError("unknown segmentation review decision")
    if ("reason" in data) != (data["decision"] == "excluded"):
        raise ValueError("only exclusions require a reason")
    for field in ("reason", "reviewer"):
        if field in data and (
            not isinstance(data[field], str) or not data[field].strip()
        ):
            raise ValueError(f"review {field} must be nonempty text")
    _number(data["samplerate"], "samplerate")
    if data["samplerate"] <= 0:
        raise ValueError("review requires a positive sample rate")
    Box.from_dict(data["song"])
    parts = data["syllables"]
    if not isinstance(parts, list) or (not parts and data["decision"] == "reviewed"):
        raise ValueError("invalid review syllable list")
    seen = {song.id}
    for item in parts:
        _fields(item, {"id", "box"})
        name = item["id"]
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("invalid or duplicate review syllable ID")
        seen.add(name)
        Box.from_dict(item["box"])
    return dict(data)


def _snapshot(
    song: Annotation, parts: Sequence[Annotation], rate: float
) -> dict[str, Any]:
    return {
        "samplerate": rate,
        "song": Box.of(song).as_dict(),
        "syllables": [{"id": a.id, "box": Box.of(a).as_dict()} for a in parts],
    }


@dataclass(frozen=True)
class Review:
    state: str
    count: int
    conflicts: tuple[str, ...]
    warnings: tuple[str, ...]
    reason: str = ""

    @property
    def can_review(self) -> bool:
        return bool(self.count and not self.conflicts and self.state != "Excluded")


def assess(song: Annotation, items: Sequence[Annotation], rate: float) -> Review:
    """Compare accepted geometry, ignoring labels, flags and search settings."""
    parts = children(song, items)
    box = Box.of(song)
    conflicts, warnings = [], []
    if any(p.start < box.start or (p.stop or 0) > box.stop for p in parts):
        conflicts.append("Syllable outside song")
    if song.channel is not None and any(p.channel != song.channel for p in parts):
        conflicts.append("Channel mismatch")
    if any((p.stop or 0) > q.start for p, q in pairwise(parts)):
        warnings.append("Overlapping syllables")
    if any(
        a.level == "syllable"
        and not a.parent
        and a.stop is not None
        and a.start < box.stop
        and a.stop > box.start
        and (song.channel is None or a.channel in (None, song.channel))
        for a in items
    ):
        warnings.append("Unassigned syllables nearby")
    saved = decision(song)
    state = "In progress" if parts else "Occurrence only"
    if saved is not None:
        matches = all(saved[k] == v for k, v in _snapshot(song, parts, rate).items())
        state = saved["decision"].capitalize() if matches else "Needs review"
    return Review(
        state,
        len(parts),
        tuple(conflicts),
        tuple(warnings),
        saved.get("reason", "") if saved else "",
    )


def decide(
    song: Annotation,
    items: Sequence[Annotation],
    rate: float,
    action: str,
    reviewer: str = "",
    reason: str = "",
) -> list[Annotation]:
    """Return one undoable edit to the song. Leave all children as they are."""
    status = assess(song, items, rate)
    if action == "reviewed" and not status.can_review:
        raise ValueError(
            "review needs at least one syllable and no unresolved conflicts"
        )
    extension = _extension(song)
    if action == "reopen":
        extension.pop(_KEY, None)
    else:
        data = _snapshot(song, children(song, items), rate)
        data["decision"] = action
        if reviewer.strip():
            data["reviewer"] = reviewer.strip()
        if action == "excluded":
            data["reason"] = reason.strip()
        extension[_KEY] = data
    extensions = dict(song.extensions)
    if set(extension) == {"version"}:
        extensions.pop("soundlab", None)
    else:
        extensions["soundlab"] = extension
    updated = replace(song, extensions=extensions)
    decision(updated)
    return [updated if a.id == song.id else a for a in items]


def _check_coverage(sound: Sound, box: Annotation, settings: SnapSettings) -> None:
    """Include the half-window padding read by _box_level."""
    assert box.stop is not None
    half = settings.window // 2
    first, last = max(0, box.start - half), min(sound.nframes, box.stop + half)
    if not any(e.start <= first and e.stop >= last for e in sound.coverage):
        raise ValueError("Missing audio in the search or background window")


def reference(song: Annotation) -> Box | None:
    """Return a song's reference in its current band and channel."""
    extension = _extension(song)
    if "background_reference" not in extension:
        return None
    data = extension["background_reference"]
    _fields(data, {"start_frame", "stop_frame"})
    if song.level != "song" or song.stop is None:
        raise ValueError("only song intervals can have a background reference")
    return replace(Box.of(song), start=data["start_frame"], stop=data["stop_frame"])


def check_overlap(song: Box, region: Box) -> None:
    if region.start < song.stop and song.start < region.stop:
        raise ValueError("Background overlaps the song. Choose another interval.")


def with_reference(song: Annotation, region: Box) -> Annotation:
    """Save frame coordinates independently of boundary and review history."""
    check_overlap(Box.of(song), region)
    extension = _extension(song)
    extension["background_reference"] = {
        "start_frame": region.start,
        "stop_frame": region.stop,
    }
    updated = replace(song, extensions={**song.extensions, "soundlab": extension})
    reference(updated)
    return updated


def measure_reference(
    sound: Sound,
    box: Annotation,
    region: Box,
    settings: SnapSettings,
) -> tuple[Background, str]:
    """Use complete analysis windows inside the explicit reference only."""
    width = region.stop - region.start
    if width < settings.window:
        raise ValueError(
            f"Select at least one full window ({settings.window} frames) of background"
        )
    if not any(
        e.start <= region.start and region.stop <= e.stop for e in sound.coverage
    ):
        raise ValueError("Missing audio in background reference")
    noise = replace(box, start=region.start, stop=region.stop)
    levels, _ = _box_level(sound, noise, settings, pad=False)
    bg = Background("reference", float(np.median(levels)), region=Box.of(noise))
    rate = sound.samplerate
    text = (
        f"song reference {region.start / rate:.3f}–{region.stop / rate:.3f} s "
        f"({1000 * width / rate:.1f} ms) · {bg.level_db:.1f} dB"
    )
    if width < 2 * settings.window:
        text += " · short reference (under two windows)"
    return bg, text


def background_for(
    sound: Sound, box: Annotation, settings: SnapSettings, items: Sequence[Annotation]
) -> tuple[Background | None, str]:
    """Measure the nearest compatible noise interval in the target band."""
    assert box.stop is not None
    margins = "the margins of the box"
    noise = [
        a
        for a in items
        if a.level == "noise"
        and a.stop is not None
        and (
            a.channel in (None, box.channel)
            or (sound.nchannels == 1 and a.channel == 0)
        )
    ]
    if not noise:
        return None, margins
    middle = box.start + box.stop
    nearest = min(noise, key=lambda a: abs(a.start + (a.stop or a.start) - middle))
    assert nearest.stop is not None
    _check_coverage(sound, nearest, settings)
    try:
        background = _background(sound, box, settings, None, nearest)
    except _NoiseTooShort:
        return None, f"{margins} (the noise marked is too short)"
    rate = sound.samplerate
    return (
        background,
        f"the noise marked at {nearest.start / rate:.2f}–{nearest.stop / rate:.2f} s",
    )


def _outside_background(
    sound: Sound, box: Annotation, settings: SnapSettings
) -> Background:
    """Pool complete columns immediately outside a song with no rough box."""
    assert box.stop is not None
    width = max(settings.window, round((box.stop - box.start) * settings.margin))
    regions = []
    levels = []
    # Stay within the same continuous stretch of audio as the song.
    for extent in sound.coverage:
        if extent.start <= box.start and extent.stop >= box.stop:
            for start, stop in (
                (max(extent.start, box.start - width), box.start),
                (box.stop, min(extent.stop, box.stop + width)),
            ):
                if stop - start < settings.window:
                    continue
                interval = replace(box, start=start, stop=stop)
                level, _ = _box_level(sound, interval, settings, pad=False)
                regions.append(Box.of(interval))
                levels.append(level)
            break
    if not levels:
        raise ValueError(
            "No complete background window outside the song. Mark noise with Ctrl+3."
        )
    return Background(
        "outside", float(np.median(np.concatenate(levels))), outside=tuple(regions)
    )


def song_background(
    sound: Sound,
    song: Annotation,
    box: Annotation,
    settings: SnapSettings,
    items: Sequence[Annotation],
) -> tuple[Background, str]:
    """Estimate background separately from the accepted syllable search limits."""
    # Anchor the choice of background to the song even for a single child.
    # Measure that audio in the band and channel of the target event.
    box = replace(box, start=song.start, stop=song.stop)
    saved = reference(song)
    if saved is not None:
        check_overlap(Box.of(song), saved)
        return measure_reference(sound, box, saved, settings)
    info = boundary_info(song)
    if info is not None and info.method == "manual":
        info = info.previous
    # A song snapped to its own margins keeps using those margins.
    if not (info and info.background and info.background.method == "margins"):
        marked, description = background_for(sound, box, settings, items)
        if marked is not None:
            return marked, f"{description} · {marked.level_db:.1f} dB"
    rate = sound.samplerate
    if info is not None and info.rough is not None and info.settings is not None:
        # Keep the original box and fractional margins. Recompute the level
        # on the current analysis grid, in the current band and channel.
        region = replace(box, start=info.rough.start, stop=info.rough.stop)
        _check_coverage(sound, region, settings)
        levels, _ = _box_level(sound, region, settings)
        if not len(levels):
            raise ValueError(
                "No complete window in the original song box. Mark noise with Ctrl+3."
            )
        fraction = info.settings.margin
        floor = _floor(levels, replace(settings, margin=fraction))
        bg = Background("song_margins", floor, region=Box.of(region), margin=fraction)
        a, b = info.rough.start / rate, info.rough.stop / rate
        width = (b - a) * fraction
        text = f"original song margins ({fraction:.1%}), {a:.3f}–{a + width:.3f} and {b - width:.3f}–{b:.3f} s"
    else:
        bg = _outside_background(sound, box, settings)
        spans = " and ".join(
            f"{r.start / rate:.3f}–{r.stop / rate:.3f}" for r in bg.outside
        )
        text = f"fallback outside song, {spans} s"
        if len(bg.outside) == 1:
            text += " (one side only)"
    return bg, f"{text} · {bg.level_db:.1f} dB"


def propose(
    sound: Sound,
    song: Annotation,
    items: Sequence[Annotation],
    channel: int | None,
    settings: SnapSettings,
    annotator: str,
) -> tuple[list[Annotation], str]:
    """Use a clean template so song metadata never propagates to syllables."""
    if song.level != "song" or song.stop is None:
        raise ValueError("Choose a song interval")
    if song.channel is not None and channel != song.channel:
        raise ValueError("Use the song channel")
    if channel is None and sound.nchannels > 1:
        raise ValueError("Choose an analysis channel")
    box = Annotation(
        song.start,
        song.stop,
        song.low,
        song.high,
        channel,
        level="syllable",
        parent=song.id,
        annotator=annotator,
    )
    _check_coverage(sound, box, settings)
    background, description = song_background(sound, song, box, settings, items)
    return _split_annotations(sound, box, settings, background), description


def apply_proposal(
    song: Annotation,
    items: Sequence[Annotation],
    parts: Sequence[Annotation],
    rate: float,
) -> list[Annotation]:
    """Add exactly the displayed proposals, never a second run."""
    status = assess(song, items, rate)
    if status.count or status.state == "Excluded":
        raise ValueError("Song has saved syllables or is excluded")
    if not parts or any(
        p.parent != song.id or p.level != "syllable" or p.stop is None for p in parts
    ):
        raise ValueError("Expected proposed syllables for this song")
    return sorted([*items, *parts], key=lambda a: (a.start, a.stop or a.start))
