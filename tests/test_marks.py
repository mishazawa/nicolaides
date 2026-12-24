"""The mark-making core: hand, ink, fills, background, lettering, proportions.

One scenario (`all_marks`) exercises every module; the parametrized test changes one style
key at a time and checks the output changes, so every key the marks read is live.
"""

import dataclasses
import math
import random

import pytest

from nicolaides.background import background_marks
from nicolaides.base_types import InkPath, Landmark
from nicolaides.fills import edge_path, scribble_between, shadow_marks, shine_strokes, whiteout
from nicolaides.hand import SIGHTED, hand_path
from nicolaides.ink import CHUNK, CHUNK_OVERLAP, ink_line
from nicolaides.lettering import letter_marks, letter_route, text_in_box
from nicolaides.proportions import transform_routes
from nicolaides.style_types import white_color
from nicolaides.scene_types import Route
from nicolaides.style import apply_overrides, load_style
from nicolaides.types import Proportions, Style

MAX_POLYGON = 2 * (CHUNK + 2 * CHUNK_OVERLAP)  # left side + right side of one chunk


def marks(points: list[tuple[float, float]], detail: float = 0.3) -> list[Landmark]:
    return [Landmark(x, y, detail) for x, y in points]


WAVE = marks([(20, 200), (120, 150), (220, 230), (320, 160), (420, 210), (520, 170)])
FACE = marks([(300, 300), (310, 290), (322, 300), (310, 312)], 0.7)

ROUTES = (
    Route("skull", tuple(marks([(250, 250), (300, 200), (360, 210), (400, 260), (380, 320), (300, 330)])), part="head"),
    Route("ear", tuple(marks([(380, 230), (420, 260), (430, 330), (400, 340)])), part="head"),
    Route("eye", tuple(marks([(340, 260), (350, 250), (360, 262), (348, 270)], 0.8)), part="eye"),
    Route("back", tuple(marks([(300, 330), (280, 420), (300, 500), (400, 500), (410, 420), (380, 330)])), part="body"),
    Route("leg", tuple(marks([(320, 500), (322, 560), (330, 600)])), part="limb"),
    Route("tail", tuple(marks([(400, 450), (450, 430), (470, 400)]))),
)

BASE_OVERRIDES = {
    # turn every optional mark on, so every key has something to change
    "background.kind": "wind_lines",
    "fills.solid_black": "scribble",
    "fills.shine_strokes": 3,
    "occlusion.mode": "whiteout",
    "proportions.warp": 8.0,
}


def base_style() -> Style:
    return apply_overrides(load_style("blind-contour"), BASE_OVERRIDES)


def all_marks(style: Style, seed: int = 3) -> list[InkPath]:
    """Every kind of mark the core makes, drawn with one style."""
    rng = random.Random(seed)
    ink = (style.nib, style.pressure, style.palette.ink)
    routes = transform_routes(ROUTES, style.proportions, "3:dog:warp")
    route_marks = [mark for route in routes for mark in route.points]
    paths: list[InkPath] = []
    paths += background_marks((0, 0, 160, 120), style.background, *ink, style.line, rng)
    paths += ink_line(hand_path(WAVE + FACE, style.line, rng), *ink, rng)
    paths += ink_line(hand_path(route_marks, style.line, rng), *ink, rng)
    edge_a = edge_path(marks([(100, 400), (110, 480), (100, 560)]), style.line, rng)
    edge_b = edge_path(marks([(130, 400), (140, 480), (135, 560)]), style.line, rng)
    paths += scribble_between(edge_a, edge_b, style.fills, *ink, style.line, rng)
    paths += shine_strokes(edge_a, edge_b, style.fills, style.nib, style.pressure, white_color(style.palette), style.line, rng)
    paths += whiteout([edge_a, edge_b], style.occlusion, white_color(style.palette), style.line, rng)
    paths += shadow_marks(marks([(200, 650), (420, 652)]), 14, style.fills, *ink, style.line, rng)
    letters, _ = letter_marks("Hi!", (300, 800), style.lettering, *ink, style.line, rng)
    paths += letters
    return paths


def fingerprint(paths: list[InkPath]) -> list[tuple]:
    return [(tuple((round(x, 3), round(y, 3)) for x, y in p.points), p.color, round(p.opacity, 3)) for p in paths]


# ---------------------------------------------------------------- determinism and chunking


def test_same_seed_same_marks():
    style = base_style()
    assert fingerprint(all_marks(style, 5)) == fingerprint(all_marks(style, 5))


def test_other_seed_other_marks():
    style = base_style()
    assert fingerprint(all_marks(style, 5)) != fingerprint(all_marks(style, 6))


@pytest.mark.parametrize("style_id", ["blind-contour", "brush-manga"])
def test_ink_is_always_chunked(style_id):
    style = apply_overrides(load_style(style_id), BASE_OVERRIDES)
    long_line = marks([(50 + 600 * (k % 2), 50 + 30 * k) for k in range(20)])
    rng = random.Random(1)
    points = hand_path(long_line, style.line, rng)
    assert len(points) > 5 * CHUNK
    paths = ink_line(points, style.nib, style.pressure, style.palette.ink, rng)
    assert len(paths) >= len(points) // CHUNK
    assert all(len(p.points) <= MAX_POLYGON for p in all_marks(style) + paths)


def test_ink_needs_two_points():
    style = load_style("brush-manga")
    rng = random.Random(0)
    assert ink_line([(1.0, 1.0)], style.nib, style.pressure, "#000", rng) == []


# ---------------------------------------------------------------- the hand


def test_hand_reaches_its_landmarks():
    style = load_style("brush-manga")
    points = hand_path(WAVE, style.line, random.Random(2))
    for mark in WAVE:
        nearest = min(math.dist(p, (mark.x, mark.y)) for p in points)
        assert nearest < 15


def test_sighted_landmarks_do_not_drift():
    style = apply_overrides(load_style("blind-contour"), {"line.blind.drift": 40.0, "line.landmark_error": 0.0})
    route = [Landmark(40 + 60 * k, 100 + (k % 2) * 40, SIGHTED) for k in range(12)]
    points = hand_path(route, style.line, random.Random(4), overshoot=(0.0, 0.0))
    assert math.dist(points[-1], (route[-1].x, route[-1].y)) < 8


def test_blind_drift_moves_the_line_away():
    style = apply_overrides(load_style("blind-contour"), {"line.blind.drift": 40.0, "line.blind.memory": 0.99})
    route = marks([(40 + 60 * k, 100 + (k % 2) * 40) for k in range(12)])
    points = hand_path(route, style.line, random.Random(4), overshoot=(0.0, 0.0))
    assert math.dist(points[-1], (route[-1].x, route[-1].y)) > 20


def test_hand_does_not_circle_close_landmarks():
    style = load_style("brush-manga")
    close = marks([(100 + 4 * k, 100) for k in range(30)])
    points = hand_path(close, style.line, random.Random(9))
    assert len(points) < 400


# ---------------------------------------------------------------- proportions


def test_neutral_proportions_are_identity():
    assert transform_routes(ROUTES, Proportions()) == ROUTES


def test_proportions_move_only_parts():
    props = dataclasses.replace(load_style("blind-contour").proportions, warp=0.0)
    moved = {r.id: r for r in transform_routes(ROUTES, props)}
    assert moved["tail"] == ROUTES[-1]
    assert moved["skull"] != ROUTES[0]

def test_warp_bends_every_route_without_tearing():
    props = Proportions(warp=30.0, warp_size=200.0)
    moved = transform_routes(ROUTES, props, "7:dog:warp")
    assert all(a != b for a, b in zip(moved, ROUTES))  # routes without a part bend too
    for before, after in zip(ROUTES, moved):
        for a, b in zip(before.points, after.points):
            assert math.dist((a.x, a.y), (b.x, b.y)) <= 30.0 * math.sqrt(2) + 1e-9
    # the same point of the plane moves the same way in every route: joins stay joined
    shared = Route("copy", ROUTES[0].points[:2])
    (twin,) = transform_routes([shared], props, "7:dog:warp")
    assert twin.points == moved[0].points[:2]


def test_warp_depends_on_its_key_only():
    props = Proportions(warp=30.0)
    assert transform_routes(ROUTES, props, "7:dog:warp") == transform_routes(ROUTES, props, "7:dog:warp")
    assert transform_routes(ROUTES, props, "7:dog:warp") != transform_routes(ROUTES, props, "8:dog:warp")


# ---------------------------------------------------------------- lettering


def test_lettering_stays_near_its_anchor():
    style = apply_overrides(load_style("blind-contour"), {"line.blind.drift": 50.0})
    paths, strokes = letter_marks("STILL\nHERE...", (350, 200), style.lettering, style.nib, style.pressure,
                                  "#000", style.line, random.Random(3))
    xs = [x for p in paths for x, _ in p.points]
    ys = [y for p in paths for _, y in p.points]
    height = style.lettering.height
    assert strokes >= 15
    assert abs((min(xs) + max(xs)) / 2 - 350) < 10
    assert 200 - height - 8 < min(ys) and max(ys) < 200 + 1.6 * height + 10


def test_letter_route_is_sighted_and_centered():
    style = load_style("blind-contour")
    route = letter_route("OK ♥", (300, 100), style.lettering)
    assert all(m.detail >= SIGHTED for m in route)
    xs = [m.x for m in route]
    assert abs((min(xs) + max(xs)) / 2 - 300) < 3


def test_unknown_glyph_is_an_error():
    style = load_style("brush-manga")
    with pytest.raises(ValueError, match="Ж"):
        letter_marks("Жук", (0, 0), style.lettering, style.nib, style.pressure, "#000", style.line, random.Random(0))


def test_text_in_box_fits_the_box():
    style = load_style("brush-manga")
    box = (100, 100, 200, 160)
    (x, y), height = text_in_box("A VERY LONG LINE", box, style.lettering)
    assert x == 150 and height < style.lettering.height
    assert 100 < y - height and y < 160


# ---------------------------------------------------------------- background


@pytest.mark.parametrize("kind", ["wind_lines", "hatching", "screentone"])
def test_background_marks_stay_in_the_box(kind):
    style = apply_overrides(load_style("brush-manga"), {"background.kind": kind})
    box = (40, 60, 300, 260)
    paths = background_marks(box, style.background, style.nib, style.pressure, "#000", style.line, random.Random(2))
    assert paths
    margin = 10
    for path in paths:
        for x, y in path.points:
            assert box[0] - margin < x < box[2] + margin and box[1] - margin < y < box[3] + margin


def test_no_background():
    style = apply_overrides(load_style("brush-manga"), {"background.kind": "none"})
    assert background_marks((0, 0, 100, 100), style.background, style.nib, style.pressure, "#000",
                            style.line, random.Random(0)) == []


# ---------------------------------------------------------------- every key changes the marks

PERTURBATIONS = {
    "line.step": 2.6,
    "line.steer": 0.5,
    "line.curvature_noise": 0.06,
    "line.landmark_error": 3.0,
    "line.overshoot": [5, 20],
    "line.max_turn": 0.3,
    "line.blind.drift": 4.0,
    "line.blind.memory": 0.8,
    "line.blind.detail_factor": 1.0,
    "line.blind.detail_step_factor": 1.0,
    "nib.kind": "round",
    "nib.base_width": 5.0,
    "nib.angle": 80,
    "nib.min_ratio": 0.5,
    "nib.max_ratio": 2.0,
    "nib.end_taper": [0.2, 0.3],
    "pressure.range": [0.8, 1.1],
    "pressure.change_chance": 0.5,
    "pressure.smoothing": 0.1,
    "lettering.height": 30,
    "lettering.width": 4.0,
    "lettering.baseline_jitter": 5.0,
    "lettering.slant_jitter": 0.2,
    "lettering.letter_spacing": 0.5,
    "proportions.head_scale": 1.0,
    "proportions.head_tilt": 10,
    "proportions.head_lift": 0,
    "proportions.body_scale": [1.0, 1.0],
    "proportions.limb_length": 1.3,
    "proportions.warp": 12.0,
    "proportions.warp_size": 150.0,
    "fills.shadow": "scribble",
    "fills.solid_black": "none",
    "fills.scribble_spacing": 4.0,
    "fills.scribble_width": 9.0,
    "fills.shine_strokes": 6,
    "occlusion.mode": "none",
    "occlusion.whiteout_row": 5.0,
    "background.kind": "hatching",
    "background.line_width": [2.0, 3.0],
    "background.row_gap": [20, 30],
    "background.opacity": [0.2, 0.3],
    "palette.ink": "#203040",
    "palette.white": "#ffffff",
}


@pytest.mark.parametrize("key", sorted(PERTURBATIONS))
def test_every_style_key_changes_the_marks(key):
    style = base_style()
    changed = apply_overrides(style, {key: PERTURBATIONS[key]})
    assert changed != style, f"{key}: perturbation equals the base value"
    assert fingerprint(all_marks(changed)) != fingerprint(all_marks(style))
