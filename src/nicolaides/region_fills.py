"""Grey inside a region: hatching and dot screentone in the band between two edges.

The band is the area between two drawn edge paths (the same band a scribble black fills):
edge A, then edge B backwards, closed. Every mark is a hand route (hard rule 1):

- hatching: parallel strokes at `angle`, `gap` px apart; with `cross` a second pass at
  `angle + 90`. Each stroke is laid along the exact inside part of its line (the band
  may be concave, so a line can cross it several times), drawn by the hand, and the drawn
  path is cut where it leaves the band, so no stroke runs outside.
A closed zone (a `tone` subject, or a fill with `area`) is turned into such a band by
`outline_halves`.

- screentone: a square grid of tiny dots, rotated by `angle`, `gap` px apart; a dot is a
  short spiral route about `dot` px across. A dot whose drawn path leaves the band is
  dropped. With `fade` the dots shrink and thin out from the start of edge A to its end.

Angles are in degrees on the page, counter-clockwise from the x axis: 0 = horizontal,
45 = "/" (up and to the right), 90 = vertical, 135 = "\\".

Inside tests use an even-odd ray cast over only the polygon edges that cross the point's
row (`Band.rows`), so a full-panel tone stays fast.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from .base_types import InkPath, Point
from .hand import hand_path, landmarks_from_points
from .ink import ink_line
from .route_helpers import spiral
from .style_types import Line, Nib, Pressure

MIN_GAP = 0.5  # px: gaps below this are treated as this (no endless loops)

# hatching
HATCH_HAND = dict(step=2.0, steer=0.25, noise=0.006, landmark_error=0.5, overshoot=(0.0, 1.5), blind=False)
HATCH_TAPER = (0.12, 0.2)
HATCH_GAP_JITTER = (0.85, 1.15)  # each gap × this
HATCH_MIN_LENGTH = 2.0  # px: shorter inside pieces are not drawn
HATCH_INSET = 0.6  # px: strokes start and end this far inside the band

# screentone
TONE_HAND = dict(step=0.5, steer=0.6, max_turn=1.2, noise=0.02, landmark_error=0.2, overshoot=(0.0, 0.3), blind=False)
TONE_TURNS = 1.25
TONE_WIDTH = 0.6  # ink width of a dot's line, × dot
TONE_RADIUS = 0.2  # spiral radius, × dot (so ink width + 2 × radius ≈ dot)
TONE_TAPER = (0.05, 0.05)  # short thin-in / thin-out: a dot is a blob, not a flick
TONE_JITTER = 0.06  # px of random shift per dot, × gap
TONE_DETAIL = 0.9
FADE_SIZE = 0.6  # with fade, the last dots are this much smaller ...
FADE_DROP = 0.75  # ... and this share of them is left out
FADE_SAMPLES = 40  # points along the band's middle line used to place a dot along it


@dataclass(frozen=True)
class Hatch:
    """One hatching fill, its scene values resolved against the style's defaults."""

    angle: float  # degrees, see module docstring
    gap: float  # px between strokes
    width: float  # ink width of a stroke
    cross: bool = False  # a second pass at angle + 90


@dataclass(frozen=True)
class Dots:
    """One screentone fill, its scene values resolved against the style's defaults."""

    angle: float  # grid rotation, degrees
    gap: float  # px between dots
    dot: float  # px across a dot
    fade: bool = False  # fewer, smaller dots towards the end of the band


@dataclass(frozen=True)
class Band:
    """The closed polygon between two edges, with its edges bucketed by integer row."""

    polygon: tuple[Point, ...]
    rows: dict[int, tuple[int, ...]]  # row -> indices of edges (i, i+1) whose y-range meets it
    middle: tuple[Point, ...]  # FADE_SAMPLES points down the middle, from the start of edge A


def band_between(a: Sequence[Point], b: Sequence[Point]) -> Band | None:
    """The band between edge `a` and edge `b` (`b` running the same way as `a`), or None
    when the edges are too short to enclose anything."""
    if len(a) < 2 or len(b) < 2:
        return None
    polygon = tuple(a) + tuple(reversed(b))
    rows: dict[int, list[int]] = {}
    n = len(polygon)
    for i in range(n):
        y0, y1 = polygon[i][1], polygon[(i + 1) % n][1]
        for row in range(math.floor(min(y0, y1)), math.floor(max(y0, y1)) + 1):
            rows.setdefault(row, []).append(i)
    a_even, b_even = even_points(a, FADE_SAMPLES), even_points(b, FADE_SAMPLES)
    middle = tuple(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for p, q in zip(a_even, b_even))
    return Band(polygon, {row: tuple(edges) for row, edges in rows.items()}, middle)


def outline_halves(outline: Sequence[Point]) -> tuple[list[Point], list[Point]]:
    """A closed zone outline as two edges running the same way, so the band between them
    is the zone: the first half, and the second half backwards. Both start at the
    outline's first point (where a fade starts) and end halfway round it."""
    points = list(outline)
    if len(points) >= 2 and points[0] != points[-1]:
        points.append(points[0])
    middle = len(points) // 2
    return points[: middle + 1], points[middle:][::-1]


def inside(band: Band, point: Point) -> bool:
    """Whether `point` is inside the band (even-odd rule)."""
    x, y = point
    polygon = band.polygon
    n = len(polygon)
    result = False
    for i in band.rows.get(math.floor(y), ()):
        (x0, y0), (x1, y1) = polygon[i], polygon[(i + 1) % n]
        if (y0 <= y < y1) or (y1 <= y < y0):
            if x0 + (y - y0) * (x1 - x0) / (y1 - y0) > x:
                result = not result
    return result


def inside_runs(band: Band, points: Sequence[Point]) -> list[list[Point]]:
    """The stretches of a drawn path that lie inside the band (cut where it leaves it)."""
    runs: list[list[Point]] = []
    current: list[Point] = []
    for point in points:
        if inside(band, point):
            current.append(point)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return [run for run in runs if len(run) >= 2]


def line_spans(band: Band, origin: Point, direction: Point) -> list[tuple[float, float]]:
    """Inside parts (t0, t1) of the line `origin + t * direction` (direction a unit vector)."""
    across = (-direction[1], direction[0])
    polygon = band.polygon
    n = len(polygon)
    hits = []
    for i in range(n):
        p, q = polygon[i], polygon[(i + 1) % n]
        sp = (p[0] - origin[0]) * across[0] + (p[1] - origin[1]) * across[1]
        sq = (q[0] - origin[0]) * across[0] + (q[1] - origin[1]) * across[1]
        if (sp <= 0 < sq) or (sq <= 0 < sp):
            t = sp / (sp - sq)
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            hits.append((x - origin[0]) * direction[0] + (y - origin[1]) * direction[1])
    hits.sort()
    return [(hits[k], hits[k + 1]) for k in range(0, len(hits) - 1, 2)]


def page_direction(angle: float) -> Point:
    """Unit vector at `angle` degrees counter-clockwise on the page (y points down)."""
    radians = math.radians(angle)
    return (math.cos(radians), -math.sin(radians))


def hatching_between(
    a: Sequence[Point],
    b: Sequence[Point],
    hatch: Hatch,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """Parallel hand strokes clipped to the band between edges `a` and `b` (same direction)."""
    band = band_between(a, b)
    if band is None:
        return []
    angles = [hatch.angle, hatch.angle + 90] if hatch.cross else [hatch.angle]
    paths: list[InkPath] = []
    for angle in angles:
        paths += hatching_pass(band, angle, hatch, nib, pressure, color, line, rng)
    return paths


def hatching_pass(
    band: Band, angle: float, hatch: Hatch, nib: Nib, pressure: Pressure, color: str, line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """One set of parallel strokes at `angle`."""
    direction = page_direction(angle)
    across = (-direction[1], direction[0])
    gap = max(hatch.gap, MIN_GAP)
    offsets = [p[0] * across[0] + p[1] * across[1] for p in band.polygon]
    paths: list[InkPath] = []
    offset = min(offsets) + gap * rng.uniform(0.3, 0.7)
    while offset < max(offsets):
        origin = (across[0] * offset, across[1] * offset)
        for t0, t1 in line_spans(band, origin, direction):
            t0, t1 = t0 + HATCH_INSET, t1 - HATCH_INSET
            if t1 - t0 < HATCH_MIN_LENGTH:
                continue
            start = (origin[0] + direction[0] * t0, origin[1] + direction[1] * t0)
            end = (origin[0] + direction[0] * t1, origin[1] + direction[1] * t1)
            middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
            step = min(HATCH_HAND["step"], (t1 - t0) / 3)
            drawn = hand_path(landmarks_from_points([start, middle, end]), line, rng, **{**HATCH_HAND, "step": step})
            for run in inside_runs(band, drawn):
                paths += ink_line(run, nib, pressure, color, rng, width=hatch.width, end_taper=HATCH_TAPER)
        offset += gap * rng.uniform(*HATCH_GAP_JITTER)
    return paths


def screentone_between(
    a: Sequence[Point],
    b: Sequence[Point],
    tone: Dots,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """A rotated square grid of tiny hand-drawn dots inside the band between `a` and `b`."""
    band = band_between(a, b)
    if band is None:
        return []
    gap = max(tone.gap, MIN_GAP)
    u = page_direction(tone.angle)
    v = (-u[1], u[0])
    us = [p[0] * u[0] + p[1] * u[1] for p in band.polygon]
    vs = [p[0] * v[0] + p[1] * v[1] for p in band.polygon]
    paths: list[InkPath] = []
    for j in range(math.floor(min(vs) / gap), math.ceil(max(vs) / gap) + 1):
        for i in range(math.floor(min(us) / gap), math.ceil(max(us) / gap) + 1):
            x = u[0] * i * gap + v[0] * j * gap + rng.uniform(-1, 1) * gap * TONE_JITTER
            y = u[1] * i * gap + v[1] * j * gap + rng.uniform(-1, 1) * gap * TONE_JITTER
            if not inside(band, (x, y)):
                continue
            size = tone.dot
            if tone.fade:
                along = position_along(band, (x, y))
                if rng.random() < FADE_DROP * along:
                    continue
                size *= 1 - FADE_SIZE * along
            paths += tone_dot(band, (x, y), size, nib, pressure, color, line, rng)
    return paths


def tone_dot(
    band: Band, center: Point, size: float, nib: Nib, pressure: Pressure, color: str, line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """One dot about `size` px across: a short spiral through the hand. Nothing if any of
    it would land outside the band."""
    route = spiral(center, max(size * TONE_RADIUS, 0.05), turns=TONE_TURNS, detail=TONE_DETAIL)
    drawn = hand_path(route, line, rng, **TONE_HAND)
    if len(drawn) < 2 or not all(inside(band, p) for p in drawn):
        return []
    return ink_line(drawn, nib, pressure, color, rng, width=size * TONE_WIDTH, end_taper=TONE_TAPER)


def position_along(band: Band, point: Point) -> float:
    """0 at the start of the band (where edge A starts), 1 at its end."""
    middle = band.middle
    nearest = min(range(len(middle)), key=lambda k: math.dist(middle[k], point))
    return nearest / (len(middle) - 1)


def even_points(points: Sequence[Point], count: int) -> list[Point]:
    """`count` points evenly spaced by length along a polyline, both ends included."""
    lengths = [0.0]
    for p, q in zip(points, points[1:]):
        lengths.append(lengths[-1] + math.dist(p, q))
    total = lengths[-1]
    if total <= 0:
        return [points[0]] * count
    result = []
    k = 0
    for n in range(count):
        target = total * n / (count - 1)
        while k < len(points) - 2 and lengths[k + 1] < target:
            k += 1
        span = lengths[k + 1] - lengths[k]
        t = (target - lengths[k]) / span if span > 0 else 0.0
        p, q = points[k], points[k + 1]
        result.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return result
