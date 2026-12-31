"""Smoothed routes, white-out along an outline, and the thinner nib on fine work."""

import math
import random

import pytest

from nicolaides.base_types import Landmark
from nicolaides.compose import compose_scene
from nicolaides.errors import SceneError
from nicolaides.hand import aimed_targets
from nicolaides.ink import ink_line
from nicolaides.outline_cover import coat_outline
from nicolaides.proportions import transform_routes
from nicolaides.region_fills import band_between, inside, outline_halves
from nicolaides.scene import parse_scene
from nicolaides.smooth_curve import smooth_landmarks
from nicolaides.style import apply_overrides, load_style

HEXAGON = [Landmark(100 + 60 * math.cos(k * math.pi / 3), 100 + 60 * math.sin(k * math.pi / 3)) for k in range(6)]
HEXAGON.append(HEXAGON[0])
ARCH = [(20, 200), (20, 60), (100, 20), (180, 60), (180, 200), (160, 200), (160, 75), (100, 42), (40, 75), (40, 200), (20, 200)]
MODES = ("free", "one_line_per_subject", "one_line")


def style_with(style_id: str = "book-ink", **keys: object):
    return apply_overrides(load_style(style_id), {key.replace("__", "."): value for key, value in keys.items()})


def drawing(routes: str, more: str = ""):
    return parse_scene(f'[[subjects]]\nid = "d"\nkind = "drawing"\nroutes = [{routes}]\n{more}')


def white_points(scene, style) -> list[tuple[float, float]]:
    (subject,) = [s for s in compose_scene(scene, style, 1) if s.id == "d"]
    return [point for path in subject.paths if path.color == style.palette.white for point in path.points]


# ---------------------------------------------------------------- smooth


def test_smoothing_keeps_the_landmarks_and_rounds_the_form():
    smooth = smooth_landmarks(HEXAGON)
    assert [mark for mark in smooth if not mark.passing] == HEXAGON
    assert len(smooth) > 3 * len(HEXAGON)
    radii = [math.dist((mark.x, mark.y), (100, 100)) for mark in smooth]
    assert min(radii) > 57  # a hexagon's sides come as close as 52


def test_a_corner_stays_a_corner():
    box = [Landmark(0, 0), Landmark(100, 0), Landmark(100, 100), Landmark(0, 100), Landmark(0, 0)]
    for mark in smooth_landmarks(box):
        assert min(abs(mark.x), abs(mark.x - 100), abs(mark.y), abs(mark.y - 100)) < 1e-6


def test_smoothing_adds_no_drift_of_its_own():
    line = load_style("blind-contour").line
    smooth = smooth_landmarks(HEXAGON)
    plain_aims = aimed_targets(HEXAGON, line, line.blind.drift, line.landmark_error, random.Random(3))
    smooth_aims = aimed_targets(smooth, line, line.blind.drift, line.landmark_error, random.Random(3))
    assert [aim for aim in smooth_aims if not aim.passing] == plain_aims


def test_smoothed_route_survives_the_proportions():
    (route,) = drawing('{id = "a", part = "head", smooth = true, points = [[0, 0], [60, 20], [100, 80]]}').subjects[0].routes
    (moved,) = transform_routes([route], load_style("blind-contour").proportions)
    assert [m.passing for m in moved.points] == [m.passing for m in route.points]
    assert any(m.passing for m in moved.points)


def test_only_points_can_be_smoothed():
    with pytest.raises(SceneError, match="only a route with points"):
        drawing('{id = "a", smooth = true, spiral = {center = [10, 10], radius = 5}}')


# ---------------------------------------------------------------- white-out along the outline


def points_toml(points) -> str:
    return "[" + ", ".join(f"[{x}, {y}]" for x, y in points) + "]"


@pytest.mark.parametrize("mode", MODES)
def test_an_arch_does_not_hide_what_is_under_it(mode):
    scene = drawing(f'{{id = "arch", points = {points_toml(ARCH)}}}')
    style = style_with(occlusion__mode="whiteout", continuity__mode=mode)
    white = white_points(scene, style)
    assert white
    assert not [p for p in white if 55 < p[0] < 145 and 100 < p[1] < 190]


def test_white_covers_the_inside():
    outline = [(100 + 60 * math.cos(k / 20), 100 + 60 * math.sin(k / 20)) for k in range(126)]
    style = style_with(occlusion__mode="whiteout")
    paths = coat_outline(outline, style.occlusion.whiteout_row, "#fff", style.line, random.Random(1))
    bands = [band_between(*outline_halves(path.points)) for path in paths]
    for x in range(50, 151, 5):
        for y in range(50, 151, 5):
            if math.dist((x, y), (100, 100)) < 52:
                assert any(inside(band, (x + 0.3, y + 0.3)) for band in bands), (x, y)


def test_cover_names_the_routes_that_hide():
    routes = '{id = "line", points = [[20, 20], [180, 180]]}, {id = "zone", draw = false, points = [[100, 20], [180, 20], [180, 90]]}'
    style = style_with(occlusion__mode="whiteout")
    white = white_points(drawing(routes, 'cover = ["zone"]'), style)
    assert white and all(x > y - 5 for x, y in white)
    assert white_points(drawing(routes, "cover = []"), style) == []
    assert white_points(drawing(routes, 'cover = ["zone"]'), style_with(occlusion__mode="none")) == []


def test_cover_needs_a_known_route():
    with pytest.raises(SceneError, match='did you mean "zone"'):
        drawing('{id = "zone", points = [[0, 0], [9, 9]]}', 'cover = ["zoen"]')


# ---------------------------------------------------------------- fine work


def mean_width(paths) -> float:
    widths = []
    for path in paths:
        half = len(path.points) // 2
        widths += [math.dist(a, b) for a, b in zip(path.points[:half], path.points[half:][::-1])]
    return sum(widths) / len(widths)


def test_fine_work_is_thinner():
    style = style_with(nib__fine_width=0.5)
    points = [(float(x), 0.0) for x in range(100)]
    plain = ink_line(points, style.nib, style.pressure, "#000", random.Random(1), details=[0.3] * 100)
    fine = ink_line(points, style.nib, style.pressure, "#000", random.Random(1), details=[0.8] * 100)
    assert mean_width(fine) == pytest.approx(mean_width(plain) / 2)


@pytest.mark.parametrize("mode", MODES)
def test_fine_width_changes_only_fine_routes(mode):
    fine = drawing('{id = "a", points = [[10, 10, 0.8], [90, 40, 0.8], [150, 20, 0.8]]}')
    rough = drawing('{id = "a", points = [[10, 10], [90, 40], [150, 20]]}')
    thin, even = (style_with(continuity__mode=mode, nib__fine_width=w) for w in (0.5, 1.0))
    assert compose_scene(fine, thin, 1) != compose_scene(fine, even, 1)
    assert compose_scene(rough, thin, 1) == compose_scene(rough, even, 1)


def test_fine_width_leaves_lettering_alone():
    scene = parse_scene('[[subjects]]\nid = "t"\nkind = "text"\ntext = "STILL"\nat = [200, 100]\n')
    thin, even = (style_with(continuity__mode="one_line", nib__fine_width=w) for w in (0.5, 1.0))
    assert compose_scene(scene, thin, 1) == compose_scene(scene, even, 1)
