"""Background marks behind every subject: wind lines, hatching or screentone.

All of it is hand strokes (hard rule 1). Style keys (`[background]`):

- `kind`: `wind_lines` (brushonly `panel`: rows of long, slightly bowed horizontal strokes
  with gaps), `hatching` (parallel diagonal strokes), `screentone` (a staggered grid of tiny
  hand-drawn dots, each a short spiral route), `none` (nothing).
- `line_width`: (min, max) ink width of a stroke (screentone: of a dot's line), random per mark.
- `row_gap`: (min, max) px between rows (wind lines, hatching: random per row; screentone:
  the grid pitch, picked once per background).
- `opacity`: (min, max) opacity, random per mark.

The nib kind, pressure and ink colour come from the style as for any other line.
"""

import math
import random

from .base_types import InkPath, Point
from .hand import hand_path, landmarks_from_points
from .ink import ink_line
from .route_helpers import spiral
from .scene_types import Box
from .style_types import Background, Line, Nib, Pressure

# wind lines (brushonly `panel`)
WIND_HAND = dict(step=3.0, steer=0.08, noise=0.01, landmark_error=2.0, overshoot=(0.0, 6.0), blind=False)
WIND_TOP = 8.0  # first row this far below the top
WIND_BOTTOM = 6.0  # no row closer than this to the bottom
WIND_START = (2.0, 30.0)  # first stroke of a row starts this far in from the left
WIND_LENGTH = (80.0, 300.0)
WIND_RIGHT_MARGIN = (8.0, 14.0)  # strokes end this far in from the right (overshoot fits)
WIND_MIN_LENGTH = 30.0  # shorter leftovers at the row's end are not drawn
WIND_GAP = (10.0, 60.0)  # px between strokes in a row
WIND_BOW = 8.0  # px the middle of a stroke may sag or rise
WIND_END_WOBBLE = 6.0

# hatching
HATCH_ANGLE = math.radians(-50)  # direction of the strokes: up and to the right
HATCH_HAND = dict(step=3.0, steer=0.1, noise=0.008, landmark_error=1.5, overshoot=(0.0, 3.0), blind=False)
HATCH_MARGIN = 6.0  # strokes stay this far inside the box
HATCH_PIECE = (120.0, 260.0)  # a long diagonal is drawn as several strokes of this length
HATCH_BREAK = (4.0, 18.0)  # px left open between the pieces of one diagonal

# screentone
TONE_HAND = dict(step=0.5, steer=0.6, max_turn=1.2, noise=0.02, landmark_error=0.4, overshoot=(0.0, 0.5), blind=False)
TONE_RADIUS = 0.9  # dot radius × the dot's line width
TONE_TURNS = 1.25
TONE_MARGIN = 4.0
TONE_JITTER = 0.6  # px of random shift per dot


def background_marks(
    box: Box,
    bg: Background,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """Ink for the background inside `box` (x0, y0, x1, y1), in the style's `bg.kind`."""
    if bg.kind == "wind_lines":
        return wind_lines(box, bg, nib, pressure, color, line, rng)
    if bg.kind == "hatching":
        return hatching(box, bg, nib, pressure, color, line, rng)
    if bg.kind == "screentone":
        return screentone(box, bg, nib, pressure, color, line, rng)
    return []


def wind_lines(
    box: Box, bg: Background, nib: Nib, pressure: Pressure, color: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """Rows of long horizontal strokes with gaps, each slightly bowed (brushonly `panel`)."""
    x0, y0, x1, y1 = box
    paths: list[InkPath] = []
    y = y0 + WIND_TOP
    while y < y1 - WIND_BOTTOM:
        x = x0 + rng.uniform(*WIND_START)
        while x < x1 - 20:
            end_x = min(x1 - rng.uniform(*WIND_RIGHT_MARGIN), x + rng.uniform(*WIND_LENGTH))
            if end_x - x < WIND_MIN_LENGTH:
                break
            middle = ((x + end_x) / 2, y + rng.uniform(-WIND_BOW, WIND_BOW))
            end = (end_x, y + rng.uniform(-WIND_END_WOBBLE, WIND_END_WOBBLE))
            points = hand_path(landmarks_from_points([(x, y), middle, end]), line, rng, **WIND_HAND)
            paths += ink_line(
                points, nib, pressure, color, rng,
                width=rng.uniform(*bg.line_width), opacity=rng.uniform(*bg.opacity),
            )
            x = end_x + rng.uniform(*WIND_GAP)
        y += rng.uniform(*bg.row_gap)
    return paths


def hatching(
    box: Box, bg: Background, nib: Nib, pressure: Pressure, color: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """Parallel diagonal strokes `row_gap` apart, clipped to the box; long ones in pieces."""
    inner = (box[0] + HATCH_MARGIN, box[1] + HATCH_MARGIN, box[2] - HATCH_MARGIN, box[3] - HATCH_MARGIN)
    direction = (math.cos(HATCH_ANGLE), math.sin(HATCH_ANGLE))
    across = (-direction[1], direction[0])
    corners = [(inner[0], inner[1]), (inner[2], inner[1]), (inner[0], inner[3]), (inner[2], inner[3])]
    offsets = [c[0] * across[0] + c[1] * across[1] for c in corners]
    paths: list[InkPath] = []
    offset = min(offsets) + rng.uniform(*bg.row_gap) / 2
    while offset < max(offsets):
        segment = clip_line(inner, (across[0] * offset, across[1] * offset), direction)
        if segment is not None:
            for start, end in pieces(segment[0], segment[1], rng):
                middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
                points = hand_path(landmarks_from_points([start, middle, end]), line, rng, **HATCH_HAND)
                paths += ink_line(
                    points, nib, pressure, color, rng,
                    width=rng.uniform(*bg.line_width), opacity=rng.uniform(*bg.opacity),
                )
        offset += rng.uniform(*bg.row_gap)
    return paths


def screentone(
    box: Box, bg: Background, nib: Nib, pressure: Pressure, color: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """A staggered grid of tiny dots, each one a short hand-drawn spiral."""
    x0, y0, x1, y1 = box
    pitch = rng.uniform(*bg.row_gap)
    row_height = pitch * math.sqrt(3) / 2  # staggered rows: dots sit on a triangular grid
    paths: list[InkPath] = []
    row = 0
    y = y0 + TONE_MARGIN + pitch / 2
    while y < y1 - TONE_MARGIN:
        x = x0 + TONE_MARGIN + pitch / 2 + (pitch / 2 if row % 2 else 0.0)
        while x < x1 - TONE_MARGIN:
            width = rng.uniform(*bg.line_width)
            center = (x + rng.uniform(-TONE_JITTER, TONE_JITTER), y + rng.uniform(-TONE_JITTER, TONE_JITTER))
            route = spiral(center, width * TONE_RADIUS, turns=TONE_TURNS)
            points = hand_path(route, line, rng, **TONE_HAND)
            paths += ink_line(points, nib, pressure, color, rng, width=width, opacity=rng.uniform(*bg.opacity))
            x += pitch
        y += row_height
        row += 1
    return paths


def clip_line(box: Box, origin: Point, direction: Point) -> tuple[Point, Point] | None:
    """The part of the infinite line `origin + t * direction` inside `box`, or None."""
    x0, y0, x1, y1 = box
    t_low, t_high = -math.inf, math.inf
    for o, d, low, high in ((origin[0], direction[0], x0, x1), (origin[1], direction[1], y0, y1)):
        if abs(d) < 1e-12:
            if not low <= o <= high:
                return None
            continue
        ta, tb = (low - o) / d, (high - o) / d
        t_low, t_high = max(t_low, min(ta, tb)), min(t_high, max(ta, tb))
    if t_high - t_low < 1.0:
        return None
    start = (origin[0] + direction[0] * t_low, origin[1] + direction[1] * t_low)
    end = (origin[0] + direction[0] * t_high, origin[1] + direction[1] * t_high)
    return start, end


def pieces(start: Point, end: Point, rng: random.Random) -> list[tuple[Point, Point]]:
    """Split a long straight run into strokes a hand could draw, with small breaks."""
    length = math.dist(start, end)
    if length < 1.0:
        return []
    ux, uy = (end[0] - start[0]) / length, (end[1] - start[1]) / length
    result = []
    travelled = 0.0
    while travelled < length - 2.0:
        stop = min(length, travelled + rng.uniform(*HATCH_PIECE))
        if length - stop < HATCH_PIECE[0] / 3:
            stop = length  # don't leave a stub at the end
        a = (start[0] + ux * travelled, start[1] + uy * travelled)
        b = (start[0] + ux * stop, start[1] + uy * stop)
        result.append((a, b))
        travelled = stop + rng.uniform(*HATCH_BREAK)
    return result

