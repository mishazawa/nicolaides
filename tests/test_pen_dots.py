"""The `dots` nib: touches crowd where the hand is slow and spread out where it is fast."""

import math
import random

import pytest

from nicolaides.ink import ink_line
from nicolaides.pen_dots import distances_along, gap_at
from nicolaides.style import apply_overrides, load_style
from nicolaides.types import Style

CORNER = [(float(x), 100.0) for x in range(0, 200)] + [(200.0, 100.0 + y) for y in range(0, 200)]


def style_with(**nib: object) -> Style:
    return apply_overrides(load_style("dotted-contour"), {f"nib.{key}": value for key, value in nib.items()})


def centers(style: Style, seed: int = 1) -> list[tuple[float, float]]:
    paths = ink_line(CORNER, style.nib, style.pressure, "#000", random.Random(seed))
    return [
        (sum(x for x, _ in path.points) / len(path.points), sum(y for _, y in path.points) / len(path.points))
        for path in paths
    ]


def test_touches_crowd_at_a_corner_and_spread_on_the_way():
    dots = centers(style_with(dot_hesitation=0))
    at_corner = [d for d in dots if math.dist(d, (200, 100)) < 15]
    midway = [d for d in dots if math.dist(d, (100, 100)) < 15]
    assert len(at_corner) > 3 * len(midway) > 0


def test_touches_stay_on_the_path():
    for x, y in centers(style_with()):
        assert abs(y - 100) < 2 or abs(x - 200) < 2


def test_same_seed_same_touches():
    style = style_with()
    assert centers(style) == centers(style)
    assert centers(style) != centers(style, seed=2)


@pytest.mark.parametrize("key, value", [("dot_gap", [2.0, 12.0]), ("dot_speedup", 5), ("dot_hesitation", 20)])
def test_every_dot_key_changes_the_marks(key, value):
    assert centers(style_with(**{key: value})) != centers(style_with())


def test_zero_gap_and_zero_speedup_still_end():
    assert centers(style_with(dot_gap=[0.0, 0.0], dot_speedup=0))


def test_gap_grows_from_a_stop():
    nib = style_with(dot_gap=[1.0, 7.0], dot_speedup=40).nib
    gaps = [gap_at(position, [0.0], nib) for position in (0, 10, 20, 40, 80)]
    assert gaps == sorted(gaps)
    assert (gaps[0], gaps[-1]) == (1.0, 7.0)


def test_distances_along():
    assert distances_along([(0, 0), (3, 4), (3, 10)]) == [0.0, 5.0, 11.0]
