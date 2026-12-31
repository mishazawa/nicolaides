"""Things built only from strokes: solid blacks, shine, white-out and cast shadows.

There are no polygon fills of shapes (hard rule 1): a black area is a scribble of hand
strokes, occlusion is white strokes laid row by row. Ported from prototypes/brushonly.py
(`scribble_between`, `scribble_blob`, `whiteout`, the ear shine and the ground shadow) and
the shadow zigzag of prototypes/oneline2.py.

Every function returns ink (`list[InkPath]`); each hand stroke is a separate pen-down line.
"""

import math
import random
from collections.abc import Sequence

from .base_types import InkPath, Landmark, Point
from .hand import hand_path, landmarks_from_points
from .ink import ink_line
from .style_types import Fills, Line, Nib, Occlusion, Pressure

# scribble_between: one stroke across the band (brushonly)
SCRIBBLE_HAND = dict(step=1.6, noise=0.02, landmark_error=1.5, overshoot=(0.0, 2.0), blind=False)
SCRIBBLE_TAPER = (0.1, 0.1)
SCRIBBLE_WIDTH_JITTER = (0.8, 1.2)
SCRIBBLE_REACH = 2  # a stroke may land up to this many samples further along the other edge

# scribble_blob: a tight looping scribble (pupils, noses)
BLOB_HAND = dict(step=1.2, steer=0.4, max_turn=0.9, landmark_error=0.6, overshoot=(0.0, 2.0), blind=False)
BLOB_ANGLE_STEP = 2.4  # rad between loop landmarks

# shine: short white strokes over a solid black
SHINE_HAND = dict(step=1.4, overshoot=(0.0, 2.0), blind=False)
SHINE_WIDTH = 3.0
SHINE_GAP = 7.0  # px between shine strokes
SHINE_LENGTH = (22.0, 32.0)
SHINE_AT = 0.3  # how far along the band the shine sits

# whiteout: rows of white strokes over a silhouette
COAT_HAND = dict(step=1.2, steer=0.5, max_turn=0.9, noise=0.002, landmark_error=0.15, overshoot=(0.0, 0.0), blind=False)
COAT_THIN = 5  # a coat stroke is nearly straight: every 5th point of it is enough
WHITEOUT_PRESSURE = Pressure(range=(0.95, 1.0), change_chance=1.0, smoothing=0.04)
COAT_LEAD = 8.0  # px a coat stroke starts before its span and runs on after it
COAT_TAPER = (0.0, 0.0)  # full width to the very end
WHITEOUT_BAND = 1.3  # contour points within row × this of a row count for that row

# shadows
SHADOW_SCRIBBLE_HAND = dict(step=3.0, steer=0.1, noise=0.012, blind=False)
SHADOW_SCRIBBLE_WIDTH = (0.35, 0.7)  # × nib.base_width
SHADOW_ROW_FACTOR = 0.6  # scribble shadow rows are scribble_spacing × this apart
SHADOW_ZIGZAG_DETAIL = 0.25
SHADOW_ROW_LANDMARK_GAP = 60.0  # px between landmarks of a scribble shadow row
SHADOW_PINCH = 0.15  # outer rows are shorter by up to this fraction of the length at each end


def scribble_between(
    a_points: Sequence[Point],
    b_points: Sequence[Point],
    fills: Fills,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """A solid black: back-and-forth strokes across the band between two edge paths.

    Edges are hand paths (see `edge_path`), both running the same way. Strokes are
    `fills.scribble_spacing` apart and `fills.scribble_width` wide. Nothing when
    `fills.solid_black = "none"`.
    """
    if fills.solid_black == "none" or len(a_points) < 2 or len(b_points) < 2:
        return []
    a = resample(a_points, fills.scribble_spacing)
    b = resample(b_points, fills.scribble_spacing)
    count = min(len(a), len(b))
    paths: list[InkPath] = []
    for i in range(count):
        j = min(count - 1, i + rng.randint(0, SCRIBBLE_REACH))
        start, end = (a[i], b[j]) if i % 2 else (b[j], a[i])
        width = fills.scribble_width * rng.uniform(*SCRIBBLE_WIDTH_JITTER)
        points = hand_path(landmarks_from_points([start, end]), line, rng, **SCRIBBLE_HAND)
        paths += ink_line(points, nib, pressure, color, rng, width=width, end_taper=SCRIBBLE_TAPER)
    return paths


def scribble_blob(
    center: Point,
    radius: tuple[float, float],
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
    *,
    loops: int = 14,
    width: float | None = None,
) -> list[InkPath]:
    """A dark blob (pupil, nose): one tight looping scribble around `center`, radii (rx, ry)."""
    cx, cy = center
    rx, ry = radius
    marks = []
    for k in range(loops):
        angle = k * BLOB_ANGLE_STEP + rng.uniform(-0.3, 0.3)
        reach = rng.uniform(0.05, 1.0)
        marks.append(Landmark(cx + math.cos(angle) * rx * reach, cy + math.sin(angle) * ry * reach))
    points = hand_path(marks, line, rng, **BLOB_HAND)
    return ink_line(points, nib, pressure, color, rng, width=width)


def shine_strokes(
    a_points: Sequence[Point],
    b_points: Sequence[Point],
    fills: Fills,
    nib: Nib,
    pressure: Pressure,
    white: str,
    line: Line,
    rng: random.Random,
) -> list[InkPath]:
    """`fills.shine_strokes` short white strokes laid over the band between two edges.

    They sit side by side across the band, a third of the way along it, and run along it
    (brushonly: four strokes down each black ear).
    """
    count = fills.shine_strokes
    if count <= 0 or fills.solid_black == "none" or len(a_points) < 2 or len(b_points) < 2:
        return []
    a = resample(a_points, 4.0)
    b = resample(b_points, 4.0)
    n = min(len(a), len(b))
    k = min(n - 2, int(n * SHINE_AT)) if n >= 2 else 0
    mid = midpoint(a[k], b[k])
    ahead = midpoint(a[min(n - 1, k + 1)], b[min(n - 1, k + 1)])
    along = unit(ahead[0] - mid[0], ahead[1] - mid[1], fallback=(0.0, 1.0))
    across = (-along[1], along[0])
    paths: list[InkPath] = []
    for i in range(count):
        offset = (i - (count - 1) / 2) * SHINE_GAP + rng.uniform(-2, 2)
        sx, sy = mid[0] + across[0] * offset, mid[1] + across[1] * offset
        length = rng.uniform(*SHINE_LENGTH)
        lean = rng.uniform(1, 3)
        end = (sx + along[0] * length + across[0] * lean, sy + along[1] * length + across[1] * lean)
        points = hand_path(landmarks_from_points([(sx, sy), end]), line, rng, **SHINE_HAND)
        paths += ink_line(points, nib, pressure, white, rng, width=SHINE_WIDTH)
    return paths


def whiteout(
    contours: Sequence[Sequence[Point]],
    occlusion: Occlusion,
    paper_color: str,
    line: Line,
    rng: random.Random,
    *,
    inset: float = 2.5,
    width: float | None = None,
) -> list[InkPath]:
    """White strokes over the inside of a silhouette, so what is behind it doesn't show.

    `contours` are the subject's outline paths (any number, open or closed, e.g. hand paths of
    its routes). Every `occlusion.whiteout_row` px a white stroke runs between the leftmost and
    rightmost contour points near that row, `inset` px inside them (negative = outside).
    Strokes are `width` px wide, default 2 × row (brushonly: row 3.5, width 7), so rows
    overlap. Contours should be exact edge paths (`edge_path`), not inked lines. Nothing when
    `occlusion.mode` is not "whiteout".
    """
    points = [p for contour in contours for p in contour]
    if occlusion.mode != "whiteout" or len(points) < 2:
        return []
    row = occlusion.whiteout_row
    stroke_width = 2 * row if width is None else width
    ys = [p[1] for p in points]
    paths: list[InkPath] = []
    y = min(ys) + 2
    while y < max(ys) - 1:
        band = [p[0] for p in points if abs(p[1] - y) < row * WHITEOUT_BAND]
        if len(band) >= 2 and max(band) - min(band) > 2 * inset + 2:
            x0, x1 = min(band) + inset, max(band) - inset
            paths += coat_stroke((x0, y), (x1, y + rng.uniform(-1, 1)), stroke_width, paper_color, line, rng)
        y += row
    return paths


def coat_stroke(
    start: Point, end: Point, width: float, color: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """One stroke of an even coat, from `start` right to `end`, full width all the way.

    A hand settles into its direction over the first px and stops a little short of where it
    aims, which leaves gaps and a ragged edge in a coat. So it sets off before `start`, aims
    past `end`, and only the part between the two is painted.
    """
    slope = (end[1] - start[1]) / (end[0] - start[0])
    marks = landmarks_from_points(
        [(start[0] - COAT_LEAD, start[1] - COAT_LEAD * slope), (end[0] + COAT_LEAD, end[1] + COAT_LEAD * slope)]
    )
    drawn = cut_to_span(thinned(hand_path(marks, line, rng, **COAT_HAND)), start[0], end[0])
    nib = Nib(kind="round", base_width=width)
    return ink_line(drawn, nib, WHITEOUT_PRESSURE, color, rng, end_taper=COAT_TAPER)


def thinned(points: Sequence[Point]) -> list[Point]:
    """Every `COAT_THIN`th point and the last one."""
    return [*points[:-1:COAT_THIN], points[-1]]


def cut_to_span(points: Sequence[Point], x0: float, x1: float) -> list[Point]:
    """The part of a left-to-right path between `x0` and `x1`, ending exactly there."""
    kept: list[Point] = []
    for a, b in zip(points, points[1:]):
        if b[0] <= a[0] or b[0] <= x0 or a[0] >= x1:
            continue
        if not kept:
            kept.append(point_at_x(a, b, max(a[0], x0)))
        kept.append(point_at_x(a, b, min(b[0], x1)))
    return kept


def point_at_x(a: Point, b: Point, x: float) -> Point:
    return (x, a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]))


def shadow_marks(
    landmarks: Sequence[Landmark],
    width: float,
    fills: Fills,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
    *,
    one_line: bool = False,
) -> list[InkPath]:
    """A cast shadow: the band of `width` px around the center line `landmarks`.

    `fills.shadow = "zigzag"`: one hand route swinging back and forth along the band, rows
    `fills.scribble_spacing` apart (oneline2's dog shadow); it is one pen line, drawn with the
    style's own hand (blind drift included). `"scribble"`: separate thin strokes, one per row,
    rows `scribble_spacing × 0.6` apart (brushonly's ground shadow); with `one_line` (the
    one-line continuity modes) the rows are joined into one thin back-and-forth line instead.
    `"none"`: nothing. Outer rows are shorter, so the shadow is lens-shaped.
    """
    if fills.shadow == "none" or len(landmarks) < 2:
        return []
    if fills.shadow == "zigzag":
        points = hand_path(shadow_route(landmarks, width, fills, rng), line, rng)
        return ink_line(points, nib, pressure, color, rng)
    if one_line:
        route = shadow_route(landmarks, width, fills, rng)
        points = hand_path(route, line, rng, **SHADOW_SCRIBBLE_HAND)
        stroke_width = nib.base_width * sum(SHADOW_SCRIBBLE_WIDTH) / 2
        return ink_line(points, nib, pressure, color, rng, width=stroke_width, opacity=0.85)
    center = resample([(m.x, m.y) for m in landmarks], 6.0)
    if len(center) < 2:
        return []
    paths: list[InkPath] = []
    for offset in row_offsets(width, fills.scribble_spacing * SHADOW_ROW_FACTOR):
        row = sparse(band_row(center, offset + rng.uniform(-1, 1), width, rng), SHADOW_ROW_LANDMARK_GAP)
        stroke_width = nib.base_width * rng.uniform(*SHADOW_SCRIBBLE_WIDTH)
        points = hand_path(landmarks_from_points(row), line, rng, **SHADOW_SCRIBBLE_HAND)
        paths += ink_line(points, nib, pressure, color, rng, width=stroke_width, opacity=0.85)
    return paths


def shadow_route(
    landmarks: Sequence[Landmark], width: float, fills: Fills, rng: random.Random
) -> list[Landmark]:
    """The shadow as one landmark route: the zigzag, or (scribble) every row in turn,
    back and forth. Empty when `fills.shadow = "none"`."""
    if fills.shadow == "none" or len(landmarks) < 2:
        return []
    center = resample([(m.x, m.y) for m in landmarks], 6.0)
    if len(center) < 2:
        return []
    if fills.shadow == "zigzag":
        return zigzag_route(center, width, fills.scribble_spacing)
    marks: list[Landmark] = []
    for k, offset in enumerate(row_offsets(width, fills.scribble_spacing * SHADOW_ROW_FACTOR)):
        row = sparse(band_row(center, offset + rng.uniform(-1, 1), width, rng), SHADOW_ROW_LANDMARK_GAP)
        marks += landmarks_from_points(row if k % 2 == 0 else row[::-1], SHADOW_ZIGZAG_DETAIL)
    return marks


def zigzag_route(center: Sequence[Point], width: float, spacing: float) -> list[Landmark]:
    """Landmarks swinging end to end along the band, one row further across each swing."""
    marks = []
    for k, offset in enumerate(row_offsets(width, spacing)):
        row = band_row(center, offset, width, None)
        ends = [row[0], row[-1]] if k % 2 == 0 else [row[-1], row[0]]
        marks += landmarks_from_points(ends, SHADOW_ZIGZAG_DETAIL)
    return marks


def row_offsets(width: float, spacing: float) -> list[float]:
    """Offsets across a band of `width`, `spacing` apart, centered on 0."""
    count = max(2, int(width / max(spacing, 0.1)) + 1)
    return [-width / 2 + width * k / (count - 1) for k in range(count)]


def band_row(
    center: Sequence[Point], offset: float, width: float, rng: random.Random | None
) -> list[Point]:
    """The center line shifted `offset` px sideways, shortened at both ends the further it
    is from the middle (lens shape). With an rng, the ends are also jittered."""
    total = len(center) - 1
    pinch = (abs(offset) / (width / 2)) ** 2 * SHADOW_PINCH if width > 0 else 0.0
    if rng is not None:
        pinch = max(0.0, pinch + rng.uniform(-0.03, 0.03))
    first = int(total * pinch)
    last = max(first + 1, total - int(total * pinch))
    row = []
    for i in range(first, last + 1):
        nx, ny = normal_at(center, i)
        row.append((center[i][0] + nx * offset, center[i][1] + ny * offset))
    return row


def edge_path(landmarks: Sequence[Landmark], line: Line, rng: random.Random) -> list[Point]:
    """An exact hand path along landmarks (no miss, no overshoot, no drift), for the edges
    of a solid black or a whiteout contour (brushonly: `pen.path(..., wp_err=0)`)."""
    return hand_path(landmarks, line, rng, landmark_error=0.0, overshoot=(0.0, 0.0), blind=False)


def resample(points: Sequence[Point], spacing: float) -> list[Point]:
    """Points every `spacing` px along a polyline (brushonly `resample`)."""
    if not points:
        return []
    out = [points[0]]
    travelled = 0.0
    for a, b in zip(points, points[1:]):
        d = math.dist(a, b)
        travelled += d
        while travelled >= spacing:
            t = 1 - (travelled - spacing) / d if d else 0.0
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            travelled -= spacing
    return out


def sparse(points: Sequence[Point], gap: float) -> list[Point]:
    """The first and last point plus points about `gap` px apart in between: few landmarks,
    so the hand draws one smooth stroke instead of fussing over every sample."""
    if len(points) < 3:
        return list(points)
    kept = [points[0]]
    for point in points[1:-1]:
        if math.dist(kept[-1], point) >= gap and math.dist(point, points[-1]) >= gap / 2:
            kept.append(point)
    kept.append(points[-1])
    return kept


def row_spans(contour: Sequence[Point], y: float) -> list[tuple[float, float]]:
    """Inside spans (x0, x1) of a closed contour on the horizontal line at `y` (even-odd)."""
    crossings = []
    n = len(contour)
    for i in range(n):
        (x0, y0), (x1, y1) = contour[i], contour[(i + 1) % n]
        if (y0 <= y < y1) or (y1 <= y < y0):
            crossings.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
    crossings.sort()
    return [(crossings[k], crossings[k + 1]) for k in range(0, len(crossings) - 1, 2)]


def normal_at(points: Sequence[Point], i: int) -> Point:
    a = points[max(0, i - 1)]
    b = points[min(len(points) - 1, i + 1)]
    return unit(-(b[1] - a[1]), b[0] - a[0], fallback=(0.0, 1.0))


def unit(dx: float, dy: float, fallback: Point) -> Point:
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > 0 else fallback


def midpoint(a: Point, b: Point) -> Point:
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
