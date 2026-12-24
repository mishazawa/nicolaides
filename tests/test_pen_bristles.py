"""The `bristle` nib: one pen stroke inked as thin lines that wander and run dry."""

import random

import pytest

from nicolaides.base_types import InkPath
from nicolaides.ink import CHUNK, ink_line
from nicolaides.lettering import letter_marks
from nicolaides.pen_bristles import bristles_for, hand_speeds
from nicolaides.pen_dots import distances_along
from nicolaides.render import render
from nicolaides.scene import parse_scene
from nicolaides.style import apply_overrides, load_style
from nicolaides.types import Style

SHORT = [(20.0 + 2 * k, 100.0 + 0.02 * k * k) for k in range(60)]  # one chunk: a polygon per unbroken bristle
LONG = [(20.0 + 2 * k, 100.0) for k in range(60)] + [(140.0, 100.0 + 2 * k) for k in range(240)]

WET = {"bristle_dryness": 0.0, "bristle_load": 0}


def style_with(**nib: object) -> Style:
    return apply_overrides(load_style("dry-brush"), {f"nib.{key}": value for key, value in nib.items()})


def stroke(style: Style, points: list[tuple[float, float]] = SHORT, seed: int = 1, **options: object) -> list[InkPath]:
    return ink_line(points, style.nib, style.pressure, "#000", random.Random(seed), **options)


def test_one_polygon_per_bristle_when_nothing_runs_dry():
    assert len(SHORT) < CHUNK
    for count in (1, 5, 12):
        assert len(stroke(style_with(bristles=count, **WET))) == count


def test_dryness_breaks_the_bristles():
    wet = stroke(style_with(bristles=8, **WET))
    dry = stroke(style_with(bristles=8, bristle_dryness=0.8, bristle_load=0))
    assert len(wet) == 8
    assert len(dry) > 8


def test_a_dry_brush_leaves_less_ink():
    wet = stroke(style_with(**WET), LONG)
    dry = stroke(style_with(bristle_dryness=0.9, bristle_load=0), LONG)
    assert inked_points(dry) < 0.7 * inked_points(wet)


def test_a_stroke_longer_than_the_load_fades_out():
    paths = stroke(style_with(bristle_dryness=0.0, bristle_load=150), LONG)
    start = [p for p in paths if max(y for _, y in p.points) < 200]
    end = [p for p in paths if min(y for _, y in p.points) > 450]
    assert start and not end


def test_same_seed_same_bristles():
    style = style_with()
    assert stroke(style, LONG) == stroke(style, LONG)
    assert stroke(style, LONG) != stroke(style, LONG, seed=2)


@pytest.mark.parametrize(
    "key, value",
    [
        ("bristles", 5),
        ("bristle_spread", 1.0),
        ("bristle_dryness", 0.9),
        ("bristle_variation", 0.0),
        ("bristle_load", 200),
    ],
)
def test_every_bristle_key_changes_the_marks(key, value):
    assert stroke(style_with(**{key: value}), LONG) != stroke(style_with(), LONG)


def test_spread_fans_the_bristles_out():
    narrow = stroke(style_with(bristle_spread=0.0, **WET), LONG)
    wide = stroke(style_with(bristle_spread=1.5, **WET), LONG)
    assert ink_height(wide) > ink_height(narrow) + 2


def test_bristles_stay_near_the_path():
    style = style_with()
    reach = style.nib.base_width * style.pressure.range[1] * (1 + style.nib.bristle_spread)
    for path in stroke(style, LONG):
        for x, y in path.points:
            assert abs(y - 100) < reach or abs(x - 140) < reach


def test_a_thinner_line_has_fewer_bristles():
    nib = style_with(bristles=10).nib
    assert bristles_for(nib, None) == 10
    assert bristles_for(nib, nib.base_width / 2) == 5
    assert bristles_for(nib, 0.1) == 1
    assert bristles_for(nib, nib.base_width * 50) == 20


def test_a_solid_line_is_not_split():
    solid = stroke(style_with(), solid=True)
    assert len(solid) == 1


def test_letters_stay_solid():
    style = style_with(bristle_dryness=1.0)
    solid = apply_overrides(style, {"nib.kind": "round"})
    marks = [
        letter_marks("OK", (100, 100), s.lettering, s.nib, s.pressure, "#000", s.line, random.Random(4))
        for s in (style, solid)
    ]
    assert len(marks[0][0]) == len(marks[1][0])
    assert marks[0][1] == marks[1][1]


def test_the_hand_is_slow_at_ends_and_corners():
    speeds = hand_speeds(LONG, distances_along(LONG))
    assert speeds[0] == 0 and speeds[-1] == 0
    assert speeds[30] == 1.0  # the middle of the first side
    assert min(speeds[55:65]) < 0.1  # the corner


SCENE = """
[canvas]
size = [300, 200]

[[subjects]]
id = "tuft"
kind = "drawing"
routes = [
  {id = "a", smooth = true, points = [[40, 160], [80, 60], [160, 40]]},
  {id = "b", smooth = true, points = [[60, 170], [120, 90], [220, 70]]},
  {id = "c", points = [[200, 150], [260, 150]]},
]
"""


def test_data_lines_counts_pen_strokes_not_bristles():
    scene = parse_scene(SCENE)
    bristle = render(scene, style="dry-brush", seed=2, overrides={"output.formats": ["svg"]})
    solid = render(scene, style="dry-brush", seed=2, overrides={"output.formats": ["svg"], "nib.kind": "round"})
    assert 'data-lines="3"' in bristle.svg and 'data-lines="3"' in solid.svg
    assert bristle.svg.count("<path") > 3 * solid.svg.count("<path")


def inked_points(paths: list[InkPath]) -> int:
    return sum(len(path.points) for path in paths)


def ink_height(paths: list[InkPath]) -> float:
    """How tall the ink of LONG's first, horizontal side is at its middle."""
    ys = [y for path in paths for x, y in path.points if 60 < x < 100 and y < 130]
    return max(ys) - min(ys)
