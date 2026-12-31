"""A drawing subject: its routes as pen strokes, and what is made from the drawn lines.

- `route_strokes`: how the routes break into pen-down strokes. In `free` continuity a
  route is its own stroke, and the pen also lifts at a hairpin turn (`HAIRPIN`): a hand that
  may lift the pen draws a doubled-back line (a leg down and up, a zigzag blush) as separate
  strokes instead of a loop. In the one-line modes the routes are joined in order; a route
  that starts where the previous one ended continues it.
- `drawing_cover` / `drawing_fills`: the white-out and the fills use the paths the hand
  actually drew for the routes, so a black fills exactly the band between its two inked
  edges (an inker fills between the lines on the paper, not between the landmarks).
  `drawing_fills` lays every solid black (scribble + shine) first, then the other fills
  (hatching, screentone, flat, glitter) in the order they are listed.
- `zone_paths` / `zone_edge`: routes with `draw = false` are not inked; the hand still
  runs along them (closed, firmly steered) so a fill with `area` is clipped to a wobbly,
  hand-cut zone. A `tone` subject's outline is made the same way.
- `follow_drawing`: a shadow with `follows` moves with the drawing's feet as the style's
  proportions move them.
"""

import dataclasses
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .base_types import InkPath, Landmark, Point
from .coats import Flecks, flat_between, glitter_between
from .fills import scribble_between, shine_strokes, whiteout
from .hand import hand_path
from .outline_cover import cover_outlines
from .region_fills import Dots, Hatch, hatching_between, outline_halves, screentone_between
from .scene_types import Drawing, Fill, Route, Shadow, Subject, ToneZone
from .style_types import Fills, Line, Palette, Style, route_color, white_color

HAIRPIN = math.radians(125)  # free mode: the pen lifts where a route turns back more than this
SAME_POINT = 1.0  # px: a route that starts this close to the previous end continues it
WHITEOUT_INSET = 1.5
ZONE_STEER = 0.4  # zone outlines: at least this steering gain ...
ZONE_MAX_TURN = 0.9  # ... and turn rate (rad per step), so a zone keeps its shape
ZONE_ERROR = 0.4  # × line.landmark_error
FEET = 0.08  # landmarks in the lowest 8% of a drawing's height are its feet


def route_strokes(route: Route, free: bool) -> list[list[Landmark]]:
    """The route as pen-down strokes: cut at hairpins when the pen is free, else whole."""
    marks = list(route.points)
    if not free or not marks:
        return [marks]
    strokes: list[list[Landmark]] = [[marks[0]]]
    for i in range(1, len(marks)):
        strokes[-1].append(marks[i])
        if i < len(marks) - 1 and turn_angle(marks[i - 1], marks[i], marks[i + 1]) > HAIRPIN:
            strokes.append([marks[i]])
    return strokes


def turn_angle(a: Landmark, b: Landmark, c: Landmark) -> float:
    """How far the direction a->b turns to go b->c, in radians (0 = straight on, pi = back)."""
    first = math.atan2(b.y - a.y, b.x - a.x)
    second = math.atan2(c.y - b.y, c.x - b.x)
    return abs((second - first + math.pi) % (2 * math.pi) - math.pi)


def continued_routes(routes: Sequence[Route]) -> list[list[Landmark]]:
    """Each route's landmarks for one continuous line: a route that starts where the
    previous one ended loses its first landmark (the pen is already there)."""
    result: list[list[Landmark]] = []
    last: Landmark | None = None
    for route in routes:
        marks = list(route.points)
        if last is not None and marks and math.dist((last.x, last.y), (marks[0].x, marks[0].y)) < SAME_POINT:
            marks = marks[1:]
        result.append(marks)
        if route.points:
            last = route.points[-1]
    return result


def joined(pieces: Sequence[Sequence[Point]]) -> list[Point]:
    """Pieces of one line (each starting where the previous ended) as one path."""
    path: list[Point] = []
    for piece in pieces:
        skip = 1 if path and piece and piece[0] == path[-1] else 0
        path += piece[skip:]
    return path


def joined_details(pieces: Sequence[Sequence[Point]], details: Sequence[Sequence[float]]) -> list[float]:
    """The details of the points that `joined` keeps."""
    result: list[float] = []
    last: Point | None = None
    for piece, piece_details in zip(pieces, details):
        skip = 1 if last is not None and piece and piece[0] == last else 0
        result += piece_details[skip:]
        last = piece[-1] if piece else last
    return result


def drawing_cover(
    drawing: Drawing,
    paths: Sequence[Sequence[Point]],
    edges: Mapping[str, Sequence[Point]],
    style: Style,
    rng: random.Random,
) -> list[InkPath]:
    """White-out over the drawing's silhouette.

    With `cover`, exactly the inside of the routes it names (`edges` maps route ids to drawn
    paths, zone routes included). Without it, a drawing that is one closed line hides exactly
    what the line encloses, and any other drawing everything between its outermost lines
    (`paths`, the inked routes), row by row.
    """
    if style.occlusion.mode != "whiteout":
        return []
    names = closed_outline(drawing) if drawing.cover is None else drawing.cover
    if names is not None:
        outlines = [edges[name] for name in names]
        return cover_outlines(outlines, style.occlusion, white_color(style.palette), style.line, rng)
    return whiteout(paths, style.occlusion, white_color(style.palette), style.line, rng, inset=WHITEOUT_INSET)


def closed_outline(drawing: Drawing) -> tuple[str, ...] | None:
    """The drawing's only inked route when it ends where it started, else None."""
    inked = [route for route in drawing.routes if route.draw and route.ink == "black"]
    if len(inked) != 1 or len(inked[0].points) < 4:
        return None
    first, last = inked[0].points[0], inked[0].points[-1]
    if math.dist((first.x, first.y), (last.x, last.y)) >= SAME_POINT:
        return None
    return (inked[0].id,)


def drawing_fills(
    drawing: Drawing, paths: Mapping[str, Sequence[Point]], style: Style, rng: random.Random
) -> list[InkPath]:
    """The solid blacks, then the other fills. `paths` maps route ids to the paths the
    hand drew for them (zone routes with `draw = false` included)."""
    return solid_blacks(drawing, paths, style, rng) + region_fills(drawing, paths, style, rng)


def solid_blacks(
    drawing: Drawing, paths: Mapping[str, Sequence[Point]], style: Style, rng: random.Random
) -> list[InkPath]:
    """Each scribble fill: a scribble across its band, then shine strokes on top. Nothing
    when `fills.solid_black = "none"`."""
    if style.fills.solid_black == "none":
        return []
    ink, white = style.palette.ink, white_color(style.palette)
    result: list[InkPath] = []
    for fill in drawing.fills:
        if fill.kind != "scribble":
            continue
        a, b = band_edges(paths, fill)
        result += scribble_between(a, b, style.fills, style.nib, style.pressure, ink, style.line, rng)
        result += shine_strokes(a, b, style.fills, style.nib, style.pressure, white, style.line, rng)
    return result


def region_fills(
    drawing: Drawing, paths: Mapping[str, Sequence[Point]], style: Style, rng: random.Random
) -> list[InkPath]:
    """Every fill but the scribbles, in the order listed."""
    result: list[InkPath] = []
    for fill in drawing.fills:
        if fill.kind != "scribble":
            a, b = band_edges(paths, fill)
            result += region_marks(fill.kind, fill, a, b, style, rng)
    return result


def region_marks(
    pattern: str, values: Fill | ToneZone, a: Sequence[Point], b: Sequence[Point], style: Style,
    rng: random.Random,
) -> list[InkPath]:
    """One region fill in the band between `a` and `b`; nothing when the style turns that
    kind off (`fills.hatching = "none"` and so on)."""
    ink = style.palette.ink
    if pattern == "hatching" and style.fills.hatching != "none":
        hatch = resolved_hatch(values, style.fills)
        return hatching_between(a, b, hatch, style.nib, style.pressure, ink, style.line, rng)
    if pattern == "screentone" and style.fills.screentone != "none":
        dots = resolved_dots(values, style.fills)
        return screentone_between(a, b, dots, style.nib, style.pressure, ink, style.line, rng)
    if pattern == "flat" and style.fills.flat != "none" and has_ink(values.ink, style.palette):
        return flat_between(a, b, route_color(values.ink, style.palette), style.line, rng)
    if pattern == "glitter" and style.fills.glitter != "none":
        flecks = resolved_flecks(values, style.fills)
        return glitter_between(a, b, flecks, style.palette.glitter, style.line, rng)
    return []


def has_ink(ink: str, palette: Palette) -> bool:
    """Whether a flat of this ink can be laid. Without a spot colour a spot flat is left out,
    so the form stays paper: a pink skirt must not turn into a black one."""
    return ink != "spot" or palette.spot is not None


def band_edges(paths: Mapping[str, Sequence[Point]], fill: Fill) -> tuple[list[Point], list[Point]]:
    """A fill's two edges, running the same way: its two routes (`between`), or the two
    halves of its closed zone route (`area`)."""
    if fill.area is not None:
        return outline_halves(paths[fill.area])
    assert fill.between is not None
    a = list(paths[fill.between[0]])
    return a, same_direction(a, paths[fill.between[1]])


def zone_paths(routes: Sequence[Route], line: Line, rng: random.Random) -> dict[str, list[Point]]:
    """Hand paths of the routes that are not inked (`draw = false`): closed, sighted, no
    run-on past the end. They bound fills and may be named in `cover`."""
    return {route.id: zone_edge(route.points, line, rng) for route in routes if not route.draw}


def zone_edge(points: Sequence[Landmark], line: Line, rng: random.Random) -> list[Point]:
    """A closed zone outline as the hand cuts it, ending back at its start: the style's
    step and wandering, but steered firmly (corners stay corners), smaller misses, no blind
    drift and no run-on past the end."""
    marks = list(points)
    if marks and (marks[0].x, marks[0].y) != (marks[-1].x, marks[-1].y):
        marks.append(marks[0])
    return hand_path(
        marks, line, rng,
        steer=max(line.steer, ZONE_STEER), max_turn=max(line.max_turn, ZONE_MAX_TURN),
        landmark_error=line.landmark_error * ZONE_ERROR, overshoot=(0.0, 0.0), blind=False,
    )


def resolved_hatch(values: Fill | ToneZone, fills: Fills) -> Hatch:
    return Hatch(
        angle=fills.hatching_angle if values.angle is None else values.angle,
        gap=fills.hatching_gap if values.gap is None else values.gap,
        width=fills.hatching_width,
        cross=values.cross,
    )


def resolved_dots(values: Fill | ToneZone, fills: Fills) -> Dots:
    return Dots(
        angle=fills.screentone_angle if values.angle is None else values.angle,
        gap=fills.screentone_gap if values.gap is None else values.gap,
        dot=fills.screentone_dot if values.dot is None else values.dot,
        fade=values.fade,
    )


def resolved_flecks(values: Fill | ToneZone, fills: Fills) -> Flecks:
    return Flecks(
        gap=fills.glitter_gap if values.gap is None else values.gap,
        size=fills.glitter_fleck if values.dot is None else values.dot,
    )


def same_direction(a: Sequence[Point], b: Sequence[Point]) -> list[Point]:
    """`b`, reversed if it runs against `a`: the two edges of a band are often drawn in
    opposite directions (an ear out and back), but the scribble pairs them start to start."""
    if not a or not b:
        return list(b)
    along = math.dist(a[0], b[0]) + math.dist(a[-1], b[-1])
    against = math.dist(a[0], b[-1]) + math.dist(a[-1], b[0])
    return list(b) if along <= against else list(b)[::-1]


@dataclass(frozen=True)
class Feet:
    """Where a drawing stands."""

    x: float  # mean x of its lowest landmarks
    y: float  # the lowest y
    spread: float  # how wide its lowest landmarks are


def follow_drawing(subject: Subject, subjects: Sequence[Subject], shaped: Sequence[Subject]) -> Subject:
    """A shadow with `follows`, moved (and stretched sideways) with the feet of that drawing
    from where the scene put them (`subjects`) to where the style's proportions do
    (`shaped`, the same subjects with proportions applied). Others unchanged."""
    if not isinstance(subject, Shadow) or subject.follows is None:
        return subject
    drawing = next(s for s in subjects if isinstance(s, Drawing) and s.id == subject.follows)
    moved_drawing = next(s for s in shaped if isinstance(s, Drawing) and s.id == subject.follows)
    before = feet([m for route in drawing.routes for m in route.points])
    after = feet([m for route in moved_drawing.routes for m in route.points])
    stretch = after.spread / before.spread if before.spread > 0 else 1.0
    moved = []
    for mark in subject.points:
        x = after.x + (mark.x - before.x) * stretch
        moved.append(Landmark(x, mark.y + after.y - before.y, mark.detail))
    return dataclasses.replace(subject, points=tuple(moved))


def feet(marks: Sequence[Landmark]) -> Feet:
    """The landmarks in the lowest `FEET` of the drawing's height."""
    top = min(m.y for m in marks)
    bottom = max(m.y for m in marks)
    low = [m for m in marks if m.y >= bottom - (bottom - top) * FEET]
    xs = [m.x for m in low]
    return Feet(sum(xs) / len(xs), bottom, max(xs) - min(xs))
