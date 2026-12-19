"""Song review decisions survive independent editors and require no Qt."""

from dataclasses import replace

import pytest

from sound import Annotation, AnnotationFile, read_annotation_file
from soundlab import SnapSettings, _review, manual

SONG = manual(
    Annotation(
        0,
        100,
        channel=1,
        level="song",
        label="X",
        annotator="original",
        flags={"focal"},
        extensions={"other": {"value": 1}},
    ),
    0,
    100,
)
PART = Annotation(5, 20, channel=1, level="syllable", parent=SONG.id)


def test_review_tracks_geometry_and_membership(tmp_path):
    items = [SONG, PART, replace(PART, id="later", start=25, stop=30)]
    assert _review.assess(SONG, [SONG], 48000).state == "Occurrence only"
    assert _review.assess(SONG, items, 48000).state == "In progress"
    updated = _review.decide(SONG, items, 48000, "reviewed", "reviewer")
    path = tmp_path / "review.annot.json"
    AnnotationFile(tuple(updated)).write(path)
    song, first, last = read_annotation_file(path).annotations
    assert song.annotator == "original"
    assert _review.decision(song)["reviewer"] == "reviewer"
    changed = replace(first, label="A", note="check", flags={"shifted"})
    assert _review.assess(song, [last, song, changed], 48000).state == "Reviewed"
    for change in (
        dict(start=6),
        dict(channel=0),
        dict(low=0.1, high=0.2),
        dict(parent=""),
        dict(id="new"),
    ):
        assert (
            _review.assess(song, [song, replace(first, **change), last], 48000).state
            == "Needs review"
        )
    assert _review.assess(song, [song], 48000).state == "Needs review"
    assert _review.assess(song, updated, 44100).state == "Needs review"
    assert (
        _review.assess(replace(song, stop=101), updated, 48000).state == "Needs review"
    )
    assert _review.decide(song, updated, 48000, "reopen") == items


def test_exclusion_and_conflicts():
    with pytest.raises(ValueError):
        _review.decide(SONG, [SONG], 48000, "reviewed")
    with pytest.raises(ValueError):
        _review.decide(SONG, [SONG], 48000, "excluded", reason=" ")
    song, part = _review.decide(
        SONG, [SONG, PART], 48000, "excluded", reason="interference"
    )
    status = _review.assess(song, [song, part], 48000)
    assert (
        status.state == "Excluded"
        and status.reason == "interference"
        and not status.can_review
    )
    assert part == PART
    point = replace(PART, stop=None, id="point")
    conflict = replace(PART, id="second", stop=101, channel=0)
    orphan = replace(PART, id="third", parent="")
    report = _review.assess(SONG, [SONG, PART, point, conflict, orphan], 48000)
    assert report.count == 2 and not report.can_review
    assert len(report.warnings) == len(report.conflicts) == 2


@pytest.mark.parametrize(
    "change",
    [
        {"decision": "future"},
        {"samplerate": False},
        {"syllables": []},
        {"song": {}},
        {"unknown": 1},
        {"reviewer": 3},
    ],
)
def test_bad_decision(change):
    song, _ = _review.decide(SONG, [SONG, PART], 48000, "reviewed")
    extension = dict(song.extensions["soundlab"])
    extension["segmentation_review"] = {**extension["segmentation_review"], **change}
    with pytest.raises(ValueError):
        _review.decision(replace(song, extensions={"soundlab": extension}))


def test_gap_in_analysis_padding_prevents_preview():
    from sound import Extent

    class Recording:
        nchannels = 2
        nframes = 1000
        coverage = (Extent(0, 101), Extent(110, 1000))

    with pytest.raises(ValueError, match="Missing audio"):
        _review.propose(Recording(), SONG, [SONG], 1, SnapSettings(), "")


def test_background_outside_song_uses_only_complete_windows(make_wav):
    import numpy as np

    from sound import open_sound
    from soundlab import Background, band_level

    samples = np.random.default_rng(42).standard_normal((12000, 1)).astype("float32")
    samples[:10000] *= 100
    settings = SnapSettings(margin=0.1)
    song = Annotation(0, 10000, level="song")
    with open_sound(
        make_wav("edge.wav", samples, 48000, bits=32, floating=True)
    ) as sound:
        bg, text = _review.song_background(sound, song, song, settings, [])
        assert "one side only" in text
        (region,) = bg.outside
        assert (region.start, region.stop) == (10000, 11000)
        expected = band_level(
            samples[10000:11000, 0],
            None,
            None,
            window=settings.window,
            hop=settings.hop,
            smooth=round(settings.smooth * sound.samplerate / settings.hop),
        )
        assert bg.level_db == pytest.approx(np.median(expected))
        assert Background.from_dict(bg.as_dict()) == bg
        noise = Annotation(10100, 11500, level="noise", channel=0)
        marked, _ = _review.song_background(sound, song, song, settings, [noise])
        assert marked.annotation_id == noise.id
        whole = replace(song, stop=12000)
        with pytest.raises(ValueError, match="Mark noise"):
            _review.propose(sound, whole, [], None, settings, "")


def test_manual_song_retains_original_margins_on_new_analysis_grid(make_wav):
    import numpy as np

    from sound import open_sound
    from soundlab import boundary_info, find_again, snapped

    samples = (
        np.random.default_rng(2).standard_normal((12000, 1)).astype("float32") * 0.001
    )
    samples[3000:9000] *= 100
    rough = Annotation(1000, 11000, level="song")
    settings = SnapSettings(margin=0.12)
    changed = SnapSettings(window=512, margin=0.25)
    with open_sound(
        make_wav("edit.wav", samples, 48000, bits=32, floating=True)
    ) as sound:
        song = manual(snapped(sound, rough, settings), 2500, 9500)
        expected = snapped(sound, rough, replace(changed, margin=settings.margin))
        (part,), _ = _review.propose(sound, song, [song], None, changed, "")
        bg = boundary_info(part).background
        assert bg.margin == settings.margin
        assert bg.level_db == boundary_info(expected).background.level_db
        assert find_again(sound, part).start == part.start


def test_reference_windows_stay_inside_and_follow_band(make_wav):
    import numpy as np

    from sound import open_sound
    from soundlab import Box, band_level, boundary_info, find_again

    rate = 48000
    t = np.arange(12000) / rate
    signal = np.sin(2 * np.pi * 3000 * t)
    signal[1000:3000] *= 0.001
    signal[3600:10400] *= 0.00001
    signal[5000:9000] *= 10000
    samples = signal.astype("float32")
    settings = SnapSettings(window=256, hop=64, smooth=0)
    song = Annotation(4000, 10000, 2000 / rate, 4000 / rate, level="song")
    region = Box(1000, 3000)
    song = _review.with_reference(song, region)
    with open_sound(
        make_wav("ref.wav", samples[:, None], rate, bits=32, floating=True)
    ) as sound:
        (part,), text = _review.propose(sound, song, [song], None, settings, "")
        bg = boundary_info(part).background
        levels = band_level(samples[1000:3000], song.low, song.high, window=256, hop=64)
        assert bg.level_db == pytest.approx(np.median(levels))
        assert bg.region == _review.reference(song)
        assert "41.7 ms" in text
        assert find_again(sound, part).start == part.start
        edited = manual(replace(song, low=5000 / rate, high=6000 / rate), 4200, 9900)
        changed, _ = _review.song_background(
            sound, edited, edited, replace(settings, window=512), []
        )
        assert changed.region.low == edited.low
        assert changed.level_db < bg.level_db - 20
        _, warning = _review.measure_reference(sound, song, Box(1000, 1256), settings)
        assert "short reference" in warning
        with pytest.raises(ValueError, match="full window"):
            _review.measure_reference(sound, song, Box(1000, 1255), settings)


def test_reference_validation_and_missing_audio():
    from sound import Extent
    from soundlab import Box

    class Recording:
        coverage = (Extent(0, 200), Extent(220, 1000))

    with pytest.raises(ValueError, match="overlap"):
        _review.with_reference(SONG, Box(99, 500))
    with pytest.raises(ValueError, match="Missing audio"):
        _review.measure_reference(Recording(), SONG, Box(100, 500), SnapSettings())
    bad = replace(
        SONG,
        extensions={
            "soundlab": {
                "version": 1,
                "background_reference": {"start_frame": False, "stop_frame": 123},
            }
        },
    )
    with pytest.raises(ValueError, match="integer frames"):
        _review.reference(bad)
