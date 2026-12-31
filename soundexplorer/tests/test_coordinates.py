"""Location parsing independently of the editor and clipboard."""

import pytest

from soundexplorer._coordinates import coordinate, coordinate_pair


@pytest.mark.parametrize(
    "text",
    [
        """9°56'43.35"N 83°41'27.25"W""",
        " 9°56′43.35″n   83°41′27.25″w ",
        "N 9° 56′ 43.35″ W 83° 41′ 27.25″",
        "9 56 43.35 N 83 41 27.25 W",
        "83°41′27.25″W, 9°56′43.35″N",
        "W83 41 27.25 N9 56 43.35",
        "9°56.7225'N 83°41.454167'W",
        "9.945375° N, 83.690902778° W",
        """9°56'43.35" -83°41'27.25" """,
        "9.945375, -83.690902778",
        "9.945375,-83.690902778",
        "9.945375 −83.690902778",
        "9,945375; -83,690902778",
        "9,945375 -83,690902778",
        "9,945375 N 83,690902778 W",
        "9,945375 N 83.690902778 W",
        "9.945375\n-83.690902778",
    ],
)
def test_pair(text):
    assert coordinate_pair(text) == pytest.approx(
        (9.945375, -83.69090277777778), abs=1e-8
    )


@pytest.mark.parametrize(
    "axis,text,expected",
    [
        ("latitude", "N52", 52),
        ("latitude", "-0° 30' S", -0.5),
        ("latitude", "90° 0′ 0″ N", 90),
        ("longitude", "180W", -180),
        ("longitude", "E 0° 6,3′", 0.105),
        ("longitude", "−83,69", -83.69),
        ("latitude", "1e-07", 1e-7),
        ("latitude", "0.5 S", -0.5),
    ],
)
def test_single(axis, text, expected):
    assert coordinate(text, axis) == pytest.approx(expected)


@pytest.mark.parametrize(
    "text",
    [
        "-1 N",
        "+1S",
        "9 W",
        "90°0′1″",
        "91",
        "-91",
        "1°60′",
        "9 56 60 N",
        "9 5.2 1",
        "1.5°30′",
        "9°-1′",
        "N9N",
        "",
        "NaN",
        "Inf",
        "1e300",
        "9.5 junk",
    ],
)
def test_bad_latitude(text):
    with pytest.raises(ValueError):
        coordinate(text, "latitude")


@pytest.mark.parametrize(
    "text",
    [
        "9,83",
        "N9,5",
        "83,5W",
        "9,5,83,8",
        "9 56",
        "9° 60",
        "10, -181",
        "10 N 20 N",
        "12 S, +33 W",
        "9 N 10 E extra",
        "9;10;20",
        "9 N 181 E",
        "91, -83",
        "9, 10, 11",
        "9°60′N 83°41′W",
    ],
)
def test_bad_pair(text):
    with pytest.raises(ValueError):
        coordinate_pair(text)
