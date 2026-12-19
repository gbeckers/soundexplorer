"""Plan changes to saved syllables without modifying the source document."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter
from typing import Any

from sound import Annotation

from . import _review
from ._boundaries import (
    Box,
    _extension,
    _fields,
    boundary_info,
    manual,
    with_boundaries,
)


@dataclass(frozen=True)
class Correction:
    sources: tuple[Annotation, ...]
    results: tuple[Annotation, ...]

    @property
    def needs_confirmation(self) -> bool:
        """Ordinary, unlabelled detector output needs no dialogue."""
        for a in self.sources:
            if (
                a.label
                or a.flags
                or a.note
                or a.usermetadata
                or a.extensions.keys() - {"soundlab"}
                or _extension(a).keys() - {"version", "boundaries", "derivation"}
            ):
                return True
        return False

    def apply(self, items: Sequence[Annotation]) -> list[Annotation]:
        if any(a not in items for a in self.sources):
            raise ValueError("Source syllables have changed")
        removed = {a.id for a in self.sources}
        remaining = [a for a in items if a.id not in removed]
        if any(a.parent in removed for a in remaining):
            raise ValueError("Cannot replace a syllable with dependent annotations")
        return remaining + list(self.results)


def derivation(a: Annotation) -> dict[str, Any] | None:
    """Read the immediate operation and the shared, flat ancestor records."""
    extension = _extension(a)
    if "derivation" not in extension:
        return None
    data = extension["derivation"]
    _fields(data, {"operation", "sources", "history"})
    history = data["history"]
    if not isinstance(history, dict) or a.id in history:
        raise ValueError("Invalid syllable history")
    for key, record in [*history.items(), (a.id, data)]:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Invalid source ID")
        if not isinstance(record, dict):
            raise ValueError("Invalid source record")
        if key != a.id:
            _fields(
                record,
                {
                    "box",
                    "level",
                    "parent",
                    "label",
                    "flags",
                    "note",
                    "annotator",
                    "usermetadata",
                    "extensions",
                },
                ("operation", "sources"),
            )
            Box.from_dict(record["box"])
            if "operation" not in record and "sources" not in record:
                continue
        op, ids = record.get("operation"), record.get("sources")
        if (
            op not in ("split", "merge")
            or not isinstance(ids, list)
            or len(ids) != (2 if op == "merge" else 1)
            or any(not isinstance(i, str) or i not in history for i in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Invalid source links in syllable history")
    try:
        TopologicalSorter(
            {k: v.get("sources", []) for k, v in history.items()}
        ).prepare()
    except CycleError as error:
        raise ValueError("Cyclic syllable history") from error
    return data


def _history(sources: tuple[Annotation, ...]) -> dict[str, Any]:
    """Keep prior estimates and metadata once per source, even after rejoining."""
    history: dict[str, Any] = {}
    for a in sources:
        extensions = dict(a.extensions)
        lab = _extension(a)
        prior = derivation(a)
        record: dict[str, Any] = dict(
            box=Box.of(a).as_dict(),
            level=a.level,
            parent=a.parent,
            label=a.label,
            flags=sorted(a.flags),
            note=a.note,
            annotator=a.annotator,
            usermetadata=dict(a.usermetadata),
            extensions=extensions,
        )
        if prior:
            lab.pop("derivation")
            extensions["soundlab"] = lab
            record.update(operation=prior["operation"], sources=prior["sources"])
            for key, value in prior["history"].items():
                if history.setdefault(key, value) != value:
                    raise ValueError("Conflicting syllable histories")
        if a.id in history:
            raise ValueError("Duplicate syllable history ID")
        history[a.id] = record
    return {
        "operation": "merge" if len(sources) == 2 else "split",
        "sources": [a.id for a in sources],
        "history": history,
    }


def _plan(
    sources: tuple[Annotation, ...],
    boxes: Sequence[Box],
    annotator: str,
    estimates: Sequence[Annotation] = (),
) -> Correction:
    first = sources[0]
    if any(a.level != "syllable" or a.stop is None for a in sources):
        raise ValueError("Choose a syllable interval")
    label = first.label if len(sources) == 2 and first.label == sources[1].label else ""
    origin = _history(sources)
    results = []
    for i, box in enumerate(boxes):
        a = Annotation(
            box.start,
            box.stop,
            box.low,
            box.high,
            box.channel,
            label=label,
            parent=first.parent,
            level="syllable",
            annotator=annotator,
            extensions={"soundlab": {"version": 1, "derivation": origin}},
        )
        if estimates:
            info = boundary_info(estimates[i])
            if info is None or info.method != "split" or info.result != box:
                raise ValueError("Missing or inconsistent split estimate")
            a = with_boundaries(a, info)
        else:
            a = manual(a, box.start, box.stop)
        results.append(a)
    return Correction(sources, tuple(results))


def split_at(a: Annotation, frame: int, annotator: str) -> Correction:
    box = Box.of(a)
    if type(frame) is not int or not box.start < frame < box.stop:
        raise ValueError("Choose a frame strictly inside the syllable")
    return _plan((a,), [replace(box, stop=frame), replace(box, start=frame)], annotator)


def automatic(a: Annotation, parts: Sequence[Annotation], annotator: str) -> Correction:
    if len(parts) < 2:
        raise ValueError("A split requires at least two results")
    return _plan((a,), [Box.of(p) for p in parts], annotator, parts)


def merge(
    song: Annotation,
    items: Sequence[Annotation],
    a: Annotation,
    direction: int,
    annotator: str,
) -> Correction:
    """Use consecutive children in time order, including intervening silence."""
    siblings = _review.children(song, items)
    if a not in siblings or direction not in (-1, 1):
        raise ValueError("Choose a syllable of the active song")
    index = siblings.index(a) + direction
    if not 0 <= index < len(siblings):
        raise ValueError("No neighbouring syllable in that direction")
    b = siblings[index]
    if a.channel != b.channel:
        raise ValueError("Cannot merge syllables on different channels")
    x, y = Box.of(a), Box.of(b)
    low = high = None
    if x.low is not None and y.low is not None:
        assert x.high is not None and y.high is not None
        low, high = min(x.low, y.low), max(x.high, y.high)
    box = Box(min(x.start, y.start), max(x.stop, y.stop), low, high, a.channel)
    return _plan((a, b) if direction == 1 else (b, a), [box], annotator)
