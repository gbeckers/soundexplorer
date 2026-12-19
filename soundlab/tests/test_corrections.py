"""Saved syllable corrections independent of a window."""

from dataclasses import replace

import pytest

from sound import Annotation, AnnotationFile, read_annotation_file
from soundlab import _corrections as edits
from soundlab import boundary_info, manual

SONG = Annotation(0, 100, level="song")
A = Annotation(5, 20, 0.1, 0.2, 1, level="syllable", parent=SONG.id)
B = replace(A, id="B", start=30, stop=45, low=0.15, high=0.3)


def test_split_and_rejoin_history_roundtrip(tmp_path):
    source = manual(
        replace(
            A,
            label="A",
            note="review",
            flags={"buzz"},
            annotator="first",
            usermetadata={"key": [1]},
            extensions={"other": {"x": 2}},
        ),
        5,
        20,
    )
    change = edits.split_at(source, 11, "second")
    assert change.needs_confirmation
    left, right = change.results
    assert [(a.start, a.stop) for a in change.results] == [(5, 11), (11, 20)]
    assert len({left.id, right.id, source.id}) == 3
    for part in change.results:
        assert part.parent == SONG.id and part.channel == 1
        assert (part.low, part.high) == (0.1, 0.2)
        assert (
            not part.label
            and not part.flags
            and not part.note
            and not part.usermetadata
        )
        assert part.annotator == "second" and "other" not in part.extensions
        info = boundary_info(part)
        assert info.method == "manual" and info.previous is None
    joined = edits.merge(SONG, change.apply([SONG, source]), right, -1, "third")
    assert not joined.needs_confirmation
    path = tmp_path / "test.annot.json"
    AnnotationFile((SONG, *joined.results)).write(path)
    _, result = read_annotation_file(path).annotations
    assert result.id not in (left.id, right.id, source.id)
    data = edits.derivation(result)
    assert data["operation"] == "merge" and data["sources"] == [left.id, right.id]
    history = data["history"]
    assert set(history) == {left.id, right.id, source.id}
    assert history[left.id]["sources"] == [source.id]
    saved = history[source.id]
    assert saved["extensions"] == source.extensions
    assert saved["flags"] == ["buzz"] and saved["note"] == "review"
    assert saved["usermetadata"] == source.usermetadata
    assert saved["annotator"] == "first"


@pytest.mark.parametrize("frame", [4, 5, 20, 21, 6.1, True])
def test_split_must_be_inside(frame):
    with pytest.raises(ValueError):
        edits.split_at(A, frame, "")


def test_merge_geometry_order_membership_and_dependents():
    other = replace(B, id="other", start=12, parent="another")
    point = replace(B, id="point", start=11, stop=None)
    items = [B, point, A, other, SONG]
    change = edits.merge(SONG, items, A, 1, "")
    assert not change.needs_confirmation
    (merged,) = change.results
    assert (merged.start, merged.stop, merged.low, merged.high) == (5, 45, 0.1, 0.3)
    assert change.apply(items) == [point, other, SONG, merged]
    dependent = Annotation(12, parent=A.id)
    with pytest.raises(ValueError, match="dependent"):
        change.apply([*items, dependent])
    with pytest.raises(ValueError, match="dependent"):
        edits.split_at(A, 11, "").apply([*items, dependent])
    for item, direction in [(A, -1), (B, 1), (other, 1), (point, -1)]:
        with pytest.raises(ValueError):
            edits.merge(SONG, items, item, direction, "")
    with pytest.raises(ValueError, match="channels"):
        edits.merge(SONG, [A, replace(B, channel=0)], A, 1, "")


def test_merge_overlaps_and_labels():
    a = replace(A, label="A")
    b = replace(B, start=8, stop=15, label="A", low=None, high=None)
    change = edits.merge(SONG, [a, b], b, -1, "")
    assert change.needs_confirmation
    (merged,) = change.results
    assert (merged.start, merged.stop, merged.low, merged.high) == (5, 20, None, None)
    assert merged.label == "A"
    assert edits.merge(SONG, [A, b], A, 1, "").results[0].label == ""


def test_stale_source_and_invalid_history():
    change = edits.split_at(A, 10, "")
    with pytest.raises(ValueError, match="changed"):
        change.apply([SONG, replace(A, note="changed")])
    part = change.results[0]
    ext = dict(part.extensions)
    history = ext["soundlab"]["derivation"]["history"]
    history[A.id].update(operation="split", sources=[A.id])
    with pytest.raises(ValueError, match="Cyclic"):
        edits.derivation(replace(part, extensions=ext))
    history[A.id].update(sources=["unknown"])
    with pytest.raises(ValueError, match="source links"):
        edits.derivation(replace(part, extensions=ext))
