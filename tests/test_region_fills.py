"""Hatching and screentone inside a region, and the background box (issues #6, #7)."""

import math
import random
import re

import pytest

from nicolaides.base_types import InkPath, Landmark, Point
from nicolaides.compose import BACKGROUND_ID, compose_scene
from nicolaides.drawing_marks import zone_edge
from nicolaides.errors import SceneError, StyleError
from nicolaides.region_fills import (
    Hatch,
    Dots,
    band_between,
    hatching_between,
    inside,
    outline_halves,
    screentone_between,
)
from nicolaides.render import render
from nicolaides.scene import parse_scene
from nicolaides.style import apply_overrides, load_style
from nicolaides.types import Style

STYLES = ("brush-manga", "blind-contour")

# A "C": concave, so a straight line crosses it more than once.
C_OUTER = [(300.0, 60.0), (120.0, 70.0), (60.0, 200.0), (120.0, 330.0), (300.0, 340.0)]
C_INNER = [(300.0, 120.0), (170.0, 125.0), (130.0, 200.0), (170.0, 275.0), (300.0, 280.0)]


def polyline(points: list[Point], spacing: float = 2.0) -> list[Point]:
    """Dense points along the straight pieces between `points` (a stand-in for a drawn edge)."""
    out: list[Point] = []
    for a, b in zip(points, points[1:]):
        count = max(1, int(math.dist(a, b) / spacing))
        out += [(a[0] + (b[0] - a[0]) * k / count, a[1] + (b[1] - a[1]) * k / count) for k in range(count)]
    return out + [points[-1]]


EDGE_A = polyline(C_OUTER)
EDGE_B = polyline(C_INNER)


def hatch_marks(style: Style, hatch: Hatch, seed: int = 1) -> list[InkPath]:
    return hatching_between(EDGE_A, EDGE_B, hatch, style.nib, style.pressure, "#000", style.line, random.Random(seed))


def tone_marks(style: Style, tone: Dots, seed: int = 1, a=EDGE_A, b=EDGE_B) -> list[InkPath]:
    return screentone_between(a, b, tone, style.nib, style.pressure, "#000", style.line, random.Random(seed))


def fingerprint(paths: list[InkPath]) -> list[tuple]:
    return [tuple((round(x, 3), round(y, 3)) for x, y in p.points) for p in paths]


def distance_to_outline(point: Point, polygon: tuple[Point, ...]) -> float:
    best = math.inf
    for i in range(len(polygon)):
        (x0, y0), (x1, y1) = polygon[i], polygon[(i + 1) % len(polygon)]
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy
        t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((point[0] - x0) * dx + (point[1] - y0) * dy) / length2))
        best = min(best, math.dist(point, (x0 + dx * t, y0 + dy * t)))
    return best


def assert_inside_band(paths: list[InkPath], tolerance: float) -> None:
    band = band_between(EDGE_A, EDGE_B)
    assert band is not None
    for path in paths:
        for point in path.points:
            assert inside(band, point) or distance_to_outline(point, band.polygon) <= tolerance, point


# ---------------------------------------------------------------- the band


def test_inside_follows_a_concave_band():
    band = band_between(EDGE_A, EDGE_B)
    assert inside(band, (90, 200))  # in the C's back
    assert inside(band, (250, 90))  # in its upper arm
    assert not inside(band, (220, 200))  # in its mouth
    assert not inside(band, (40, 200)) and not inside(band, (250, 20))


# ---------------------------------------------------------------- hatching


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("cross", [False, True])
def test_hatching_stays_inside_a_concave_band(style_id, cross):
    style = load_style(style_id)
    hatch = Hatch(angle=0.0, gap=4.0, width=style.fills.hatching_width, cross=cross)  # 0°: crosses the C twice
    paths = hatch_marks(style, hatch)
    assert len(paths) > 40
    max_half_width = style.fills.hatching_width * style.pressure.range[1] * style.nib.max_ratio / 2
    assert_inside_band(paths, max_half_width + 0.5)


def test_hatching_is_deterministic():
    style = load_style("brush-manga")
    hatch = Hatch(angle=45.0, gap=5.0, width=1.7)
    assert fingerprint(hatch_marks(style, hatch, 3)) == fingerprint(hatch_marks(style, hatch, 3))
    assert fingerprint(hatch_marks(style, hatch, 3)) != fingerprint(hatch_marks(style, hatch, 4))


def stroke_directions(paths: list[InkPath]) -> list[float]:
    """Rough direction (deg, 0..180) of each polygon's long axis."""
    result = []
    for path in paths:
        a, b = max(((p, q) for p in path.points[:3] for q in path.points), key=lambda pq: math.dist(*pq))
        result.append(math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0])) % 180)
    return result


def test_cross_hatching_adds_a_second_direction():
    style = apply_overrides(load_style("brush-manga"), {"nib.kind": "round"})
    single = hatch_marks(style, Hatch(angle=45.0, gap=6.0, width=1.7))
    crossed = hatch_marks(style, Hatch(angle=45.0, gap=6.0, width=1.7, cross=True))
    assert len(crossed) > 1.6 * len(single)
    near = lambda angle, d: min(abs(d - angle), 180 - abs(d - angle)) < 20
    assert sum(near(135, d) for d in stroke_directions(crossed)) > len(crossed) / 3
    assert sum(near(135, d) for d in stroke_directions(single)) < len(single) / 10


# ---------------------------------------------------------------- screentone


@pytest.mark.parametrize("style_id", STYLES)
def test_screentone_dots_stay_inside_a_concave_band(style_id):
    style = load_style(style_id)
    tone = Dots(angle=45.0, gap=6.0, dot=3.2)
    paths = tone_marks(style, tone)
    assert len(paths) > 300
    assert_inside_band(paths, tone.dot)


def test_screentone_is_deterministic():
    style = load_style("brush-manga")
    tone = Dots(angle=45.0, gap=6.0, dot=3.0)
    assert fingerprint(tone_marks(style, tone, 2)) == fingerprint(tone_marks(style, tone, 2))
    assert fingerprint(tone_marks(style, tone, 2)) != fingerprint(tone_marks(style, tone, 5))


def test_screentone_gap_and_dot_set_density_and_size():
    style = load_style("brush-manga")
    base = tone_marks(style, Dots(45.0, 6.0, 3.0))
    assert len(tone_marks(style, Dots(45.0, 4.0, 3.0))) > 1.8 * len(base)
    size = lambda paths: sum(max(x for x, _ in p.points) - min(x for x, _ in p.points) for p in paths) / len(paths)
    assert size(tone_marks(style, Dots(45.0, 6.0, 5.0))) > 1.3 * size(base)


def test_fade_thins_the_dots_out_towards_the_end_of_the_band():
    style = load_style("brush-manga")
    top = polyline([(20.0, 20.0), (420.0, 20.0)])
    bottom = polyline([(20.0, 220.0), (420.0, 220.0)])
    flat = tone_marks(style, Dots(45.0, 6.0, 3.0), a=top, b=bottom)
    faded = tone_marks(style, Dots(45.0, 6.0, 3.0, fade=True), a=top, b=bottom)
    assert len(faded) < 0.75 * len(flat)
    center_x = lambda p: sum(x for x, _ in p.points) / len(p.points)
    start = [p for p in faded if center_x(p) < 120]
    end = [p for p in faded if center_x(p) > 320]
    assert len(end) < 0.6 * len(start)  # top runs left to right: the tone fades to the right


# ---------------------------------------------------------------- in a scene

SCENE = """
seed = 5
[canvas]
size = [400, 400]
{overrides}

[[subjects]]
id = "box"
kind = "drawing"
routes = [
  {{id = "top", points = [[40, 60], [200, 50], [360, 60]]}},
  {{id = "bottom", points = [[40, 200], [200, 210], [360, 200]]}},
  {{id = "low_top", points = [[40, 240], [360, 240]]}},
  {{id = "low_bottom", points = [[40, 360], [360, 360]]}},
]
fills = [{fills}]
"""

BOTH = (
    '{kind = "hatching", between = ["top", "bottom"]}, '
    '{kind = "screentone", between = ["low_top", "low_bottom"]}'
)


def scene(fills: str = BOTH, overrides: str = ""):
    return parse_scene(SCENE.format(fills=fills, overrides=f"[overrides]\n{overrides}" if overrides else ""))


def drawing_ink(scene_value, style: Style, seed: int = 5):
    """The drawing's ink, without white-out (so the paths are fills, then line work)."""
    style = apply_overrides(style, {"occlusion.mode": "none"})
    subjects = {s.id: s for s in compose_scene(scene_value, style, seed)}
    return subjects["box"]


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("mode", ["free", "one_line_per_subject", "one_line"])
def test_fills_are_laid_before_the_line_work_and_not_counted(style_id, mode):
    style = apply_overrides(load_style(style_id), {"continuity.mode": mode})
    bare = drawing_ink(scene(""), style)
    filled = drawing_ink(scene(), style)
    assert filled.lines == bare.lines
    assert len(filled.paths) > len(bare.paths) + 200
    assert fingerprint(list(filled.paths[-len(bare.paths):])) == fingerprint(list(bare.paths))


def test_solid_blacks_come_before_grey_fills_whatever_the_listed_order():
    style = load_style("brush-manga")
    black_only = drawing_ink(scene('{kind = "scribble", between = ["top", "bottom"]}'), style)
    both = drawing_ink(scene(
        '{kind = "screentone", between = ["low_top", "low_bottom"]}, {kind = "scribble", between = ["top", "bottom"]}'
    ), style)
    bare = drawing_ink(scene(""), style)
    blacks = len(black_only.paths) - len(bare.paths)
    assert fingerprint(list(both.paths[:blacks])) == fingerprint(list(black_only.paths[:blacks]))


def test_one_line_fills_ignore_the_travel_between_routes():
    """In one-line modes the pen travels from the end of `low_top` (right) to the start of
    `low_bottom` (left); that diagonal must not cut the band in half."""
    fills = '{kind = "screentone", between = ["low_top", "low_bottom"]}'
    free = drawing_ink(scene(fills), apply_overrides(load_style("blind-contour"), {"continuity.mode": "free"}))
    one = drawing_ink(scene(fills), load_style("blind-contour"))
    bare = drawing_ink(scene(""), load_style("blind-contour"))
    dots = len(one.paths) - len(bare.paths)
    free_bare = drawing_ink(scene(""), apply_overrides(load_style("blind-contour"), {"continuity.mode": "free"}))
    free_dots = len(free.paths) - len(free_bare.paths)
    assert dots > 0.85 * free_dots


def test_blind_contour_ships_without_hatching():
    style = load_style("blind-contour")
    only = '{kind = "hatching", between = ["top", "bottom"]}'
    assert len(drawing_ink(scene(only), style).paths) == len(drawing_ink(scene(""), style).paths)


@pytest.mark.parametrize("key", ["fills.hatching", "fills.screentone"])
def test_none_skips_the_fill_kind(key):
    style = load_style("brush-manga")
    off = apply_overrides(style, {key: "none"})
    kind = key.split(".")[1]
    only = f'{{kind = "{kind}", between = ["top", "bottom"]}}'
    assert len(drawing_ink(scene(only), off).paths) == len(drawing_ink(scene(""), off).paths)
    assert len(drawing_ink(scene(only), style).paths) > len(drawing_ink(scene(""), style).paths)


NEW_KEYS = {
    "fills.hatching": "none",
    "fills.hatching_gap": 9.0,
    "fills.hatching_angle": 120.0,
    "fills.hatching_width": 3.0,
    "fills.screentone": "none",
    "fills.screentone_gap": 9.0,
    "fills.screentone_dot": 5.0,
    "fills.screentone_angle": 10.0,
}


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("key", sorted(NEW_KEYS))
def test_every_new_fills_key_changes_the_drawing(style_id, key):
    style = load_style(style_id)
    kind = key.split(".")[1].split("_")[0]
    on = {"hatching": "lines", "screentone": "dots"}[kind]
    if getattr(style.fills, kind) == "none":  # a style may ship a kind off (blind-contour: no hatching)
        if key == f"fills.{kind}":
            changed = apply_overrides(style, {key: on})
            assert fingerprint(list(drawing_ink(scene(), changed).paths)) != fingerprint(list(drawing_ink(scene(), style).paths))
            return
        style = apply_overrides(style, {f"fills.{kind}": on})
    changed = apply_overrides(style, {key: NEW_KEYS[key]})
    assert changed != style
    assert fingerprint(list(drawing_ink(scene(), changed).paths)) != fingerprint(list(drawing_ink(scene(), style).paths))


def test_fill_keys_override_the_style_defaults():
    style = load_style("brush-manga")
    plain = drawing_ink(scene(), style)
    for fills in (
        '{kind = "hatching", between = ["top", "bottom"], angle = 120}',
        '{kind = "hatching", between = ["top", "bottom"], gap = 9}',
        '{kind = "hatching", between = ["top", "bottom"], cross = true}',
        '{kind = "screentone", between = ["top", "bottom"], angle = 0}',
        '{kind = "screentone", between = ["top", "bottom"], gap = 9}',
        '{kind = "screentone", between = ["top", "bottom"], dot = 5}',
        '{kind = "screentone", between = ["top", "bottom"], fade = true}',
    ):
        kind = fills.split('"')[1]
        default = drawing_ink(scene(f'{{kind = "{kind}", between = ["top", "bottom"]}}'), style)
        assert fingerprint(list(drawing_ink(scene(fills), style).paths)) != fingerprint(list(default.paths)), fills
    assert plain


# ---------------------------------------------------------------- validation


@pytest.mark.parametrize(
    "fill, message",
    [
        ('{kind = "hatching", between = ["top", "bottom"], gapp = 4}', 'did you mean "gap"'),
        ('{kind = "hatching", between = ["top", "bottom"], dot = 4}', 'unknown key "dot"'),
        ('{kind = "scribble", between = ["top", "bottom"], angle = 4}', 'unknown key "angle"'),
        ('{kind = "screentone", between = ["top", "bottom"], fade = "yes"}', "expected true or false"),
        ('{kind = "screentone", between = ["top", "bottom"], gap = 0}', "greater than 0"),
        ('{kind = "screentone", between = ["top", "bottom"], dot = -1}', "greater than 0"),
        ('{kind = "hatching", between = ["top", "bottom"], angle = "up"}', "expected a number"),
        ('{kind = "screentones", between = ["top", "bottom"]}', 'did you mean "screentone"'),
    ],
)
def test_bad_fill_keys_are_errors(fill, message):
    with pytest.raises(SceneError, match=message):
        scene(fill)


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"fills.hatching_gap": 0}, "greater than 0"),
        ({"fills.screentone_dot": -2}, "greater than 0"),
        ({"fills.hatching": "dots"}, "not allowed"),
        ({"fills.screentone_gapp": 3}, 'did you mean "screentone_gap"'),
        ({"background.box": [100, 0, 50, 10]}, "x0 < x1"),
        ({"background.box": [0, 0, 10]}, "a list of 4 numbers, got 3 items"),
    ],
)
def test_bad_style_values_are_errors(overrides, message):
    with pytest.raises(StyleError, match=message):
        apply_overrides(load_style("brush-manga"), overrides)


# ---------------------------------------------------------------- background box


def background_paths(style: Style, scene_value=None) -> list[InkPath]:
    subjects = compose_scene(scene_value or scene(""), style, 5)
    found = [s for s in subjects if s.id == BACKGROUND_ID]
    return list(found[0].paths) if found else []


@pytest.mark.parametrize("kind", ["wind_lines", "hatching", "screentone"])
def test_background_box_limits_the_background(kind):
    style = apply_overrides(load_style("brush-manga"), {"background.kind": kind})
    whole = background_paths(style)
    boxed = background_paths(apply_overrides(style, {"background.box": [0, 160, 400, 400]}))
    assert whole and boxed and len(boxed) < len(whole)
    assert min(y for p in whole for _, y in p.points) < 40
    margin = 10
    assert all(y > 160 - margin for p in boxed for _, y in p.points)


def test_background_box_outside_the_canvas_draws_nothing():
    style = apply_overrides(load_style("brush-manga"), {"background.kind": "screentone", "background.box": [500, 500, 600, 600]})
    assert background_paths(style) == []


def test_background_box_from_scene_overrides():
    boxed = scene("", '"background.kind" = "screentone"\n"background.box" = [0, 300, 400, 400]')
    style = apply_overrides(load_style("brush-manga"), boxed.overrides)  # as render does
    paths = background_paths(style, boxed)
    assert paths and all(y > 290 for p in paths for _, y in p.points)


# ---------------------------------------------------------------- hand-outlined zones (tone subject, area fills)

C_ZONE = C_OUTER + C_INNER[::-1]  # the C as one closed outline


def zone_marks(style: Style, pattern: str, seed: int = 1) -> tuple[list[InkPath], list[Point]]:
    rng = random.Random(seed)
    edge = zone_edge([Landmark(x, y) for x, y in C_ZONE], style.line, rng)
    a, b = outline_halves(edge)
    if pattern == "hatching":
        marks = hatching_between(a, b, Hatch(0.0, 4.0, 1.7), style.nib, style.pressure, "#000", style.line, rng)
    else:
        marks = screentone_between(a, b, Dots(45.0, 6.0, 3.0), style.nib, style.pressure, "#000", style.line, rng)
    return marks, edge


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("pattern", ["hatching", "screentone"])
def test_zone_marks_stay_inside_the_hand_drawn_outline(style_id, pattern):
    style = load_style(style_id)
    marks, edge = zone_marks(style, pattern)
    assert len(marks) > 40
    band = band_between(*outline_halves(edge))
    for path in marks:
        for point in path.points:
            assert inside(band, point) or distance_to_outline(point, band.polygon) <= 3.5, point
    # the hand-drawn edge wobbles, but keeps the zone's shape
    assert max(min(math.dist(p, q) for q in polyline(C_ZONE + C_ZONE[:1])) for p in edge) < 16


def test_outline_halves_cover_the_whole_outline():
    a, b = outline_halves([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)])
    assert a[0] == b[0] == (0.0, 0.0) and a[-1] == b[-1]
    band = band_between(a, b)
    assert inside(band, (5, 5)) and not inside(band, (15, 5))


ZONE_SCENE = """
seed = 3
[canvas]
size = [400, 400]

[[subjects]]
id = "frame"
kind = "frame"

[[subjects]]
id = "box"
kind = "drawing"
routes = [{{id = "line", points = [[60, 300], [340, 300]]}}]

[[subjects]]
id = "zone"
kind = "tone"
points = [[60, 60], [300, 70], [320, 200], [180, 140], [70, 220]]
{extra}
"""


def zone_scene(extra: str = ""):
    return parse_scene(ZONE_SCENE.format(extra=extra))


def zone_ink(extra: str, style: Style):
    return {s.id: s for s in compose_scene(zone_scene(extra), style, 3)}["zone"]


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("mode", ["free", "one_line_per_subject", "one_line"])
def test_tone_outline_is_inked_only_on_request(style_id, mode):
    style = apply_overrides(load_style(style_id), {"continuity.mode": mode})
    plain = zone_ink("", style)
    outlined = zone_ink("outline = true", style)
    assert plain.lines == 0 and outlined.lines == 1
    assert len(plain.paths) > 100
    assert len(outlined.paths) > len(plain.paths)
    xs = [x for p in plain.paths for x, _ in p.points]
    ys = [y for p in plain.paths for _, y in p.points]
    assert 50 < min(xs) and max(xs) < 330 and 50 < min(ys) and max(ys) < 230


def test_tone_zone_keys_and_patterns_change_the_marks():
    style = load_style("brush-manga")
    base = fingerprint(list(zone_ink("", style).paths))
    for extra in ('pattern = "hatching"', "gap = 4", "dot = 5", "angle = 0", "fade = true",
                  'pattern = "hatching"\ncross = true'):
        assert fingerprint(list(zone_ink(extra, style).paths)) != base, extra
    off = apply_overrides(style, {"fills.screentone": "none"})
    assert zone_ink("", off).paths == ()


def test_tones_come_after_the_frame_in_blind_contour(fake_png):
    result = render(zone_scene(), style="blind-contour")
    order = re.findall(r'data-subject="([^"]+)"', result.svg)
    assert order == ["frame", "zone", "box"]
    assert 'data-subject="zone" data-kind="tone" data-lines="0"' in result.svg


AREA_SCENE = """
seed = 3
[canvas]
size = [400, 400]

[[subjects]]
id = "pot"
kind = "drawing"
routes = [
  {{id = "body", points = [[100, 100], [300, 100], [320, 250], [250, 330], [140, 330], [80, 250], [100, 100]]}},
  {{id = "shade", {draw}points = [[230, 110], [300, 200], [260, 320], [210, 300], [240, 200]]}},
]
fills = [{{kind = "{kind}", area = "shade"}}]
"""


def area_ink(style: Style, kind: str = "screentone", draw: str = "draw = false, "):
    style = apply_overrides(style, {"occlusion.mode": "none"})
    scene_value = parse_scene(AREA_SCENE.format(kind=kind, draw=draw))
    return {s.id: s for s in compose_scene(scene_value, style, 3)}["pot"]


@pytest.mark.parametrize("style_id", STYLES)
@pytest.mark.parametrize("mode", ["free", "one_line_per_subject", "one_line"])
def test_area_fill_with_an_undrawn_zone(style_id, mode):
    style = apply_overrides(load_style(style_id), {"continuity.mode": mode})
    hidden = area_ink(style)
    shown = area_ink(style, draw="")
    assert hidden.lines == 1 if mode != "free" else hidden.lines >= 1
    assert shown.lines >= hidden.lines
    no_fills = AREA_SCENE.format(kind="screentone", draw="draw = false, ").split("fills = ")[0]
    line_work = {s.id: s for s in compose_scene(parse_scene(no_fills), apply_overrides(style, {"occlusion.mode": "none"}), 3)}["pot"]
    assert line_work.paths  # the body is still drawn
    assert fingerprint(list(hidden.paths[-len(line_work.paths):])) == fingerprint(list(line_work.paths))
    dots = hidden.paths[: len(hidden.paths) - len(line_work.paths)]
    xs = [x for p in dots for x, _ in p.points]
    assert xs and min(xs) > 195 and max(xs) < 320  # the dots stay in the zone


def test_undrawn_route_is_not_inked():
    style = apply_overrides(load_style("brush-manga"), {"fills.screentone": "none"})
    hidden = area_ink(style)
    shown = area_ink(style, draw="")
    assert hidden.lines < shown.lines
    assert len(hidden.paths) < len(shown.paths)


@pytest.mark.parametrize("kind", ["scribble", "hatching", "screentone"])
def test_every_fill_kind_takes_an_area(kind):
    style = apply_overrides(load_style("brush-manga"), {"occlusion.mode": "none"})
    no_fills = AREA_SCENE.format(kind=kind, draw="draw = false, ").split("fills = ")[0]
    plain = {s.id: s for s in compose_scene(parse_scene(no_fills), style, 3)}["pot"]
    assert len(area_ink(style, kind).paths) > len(plain.paths)


@pytest.mark.parametrize(
    "text, message",
    [
        (ZONE_SCENE.format(extra='pattern = "hatching"\ndot = 3'), 'unknown key "dot"'),
        (ZONE_SCENE.format(extra='pattern = "screentone"\ncross = true'), 'unknown key "cross"'),
        (ZONE_SCENE.format(extra='pattern = "hatchng"'), 'did you mean "hatching"'),
        (ZONE_SCENE.format(extra="outlin = true"), 'did you mean "outline"'),
        (ZONE_SCENE.format(extra='outline = "yes"'), "expected true or false"),
        (ZONE_SCENE.format(extra="").replace("[180, 140], [70, 220]", "").replace("[320, 200], ", ""), "at least 3"),
        (AREA_SCENE.format(kind="screentone", draw="draw = 0, "), "expected true or false"),
        (AREA_SCENE.format(kind="screentone", draw="").replace('area = "shade"', 'area = "shad"'), 'did you mean "shade"'),
        (AREA_SCENE.format(kind="screentone", draw="").replace('area = "shade"', 'area = "shade", between = ["body", "shade"]'), "exactly one of"),
        (AREA_SCENE.format(kind="screentone", draw="").replace('area = "shade"', 'gap = 3'), "exactly one of"),
    ],
)
def test_bad_zone_scenes_are_errors(text, message):
    with pytest.raises(SceneError, match=message):
        parse_scene(text)
