"""A drawing subject: its routes as pen strokes, and what is made from the drawn lines.

- `route_strokes`: how the routes break into pen-down strokes. In `free` continuity a
  route is its own stroke, and the pen also lifts at a hairpin turn (`HAIRPIN`): a hand that
  may lift the pen draws a doubled-back line (a leg down and up, a zigzag blush) as separate
  strokes instead of a loop. In the one-line modes the routes are joined in order; a route
  that starts where the previous one ended continues it.
- `drawing_cover` / `solid_blacks`: the white-out and the solid blacks use the paths the
  hand actually drew for the routes, so a black fills exactly the band between its two inked
  edges (an inker fills between the lines on the paper, not between the landmarks).
- `follow_drawing`: a shadow with `follows` moves with the drawing's feet as the style's
  proportions move them.
"""

import dataclasses
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from .base_types import InkPath, Landmark, Point
from .fills import scribble_between, shine_strokes, whiteout
from .proportions import transform_routes
from .scene_types import Drawing, Route, Shadow, Subject
from .style_types import Style

HAIRPIN = math.radians(125)  # free mode: the pen lifts where a route turns back more than this
SAME_POINT = 1.0  # px: a route that starts this close to the previous end continues it
WHITEOUT_INSET = 1.5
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


def drawing_cover(paths: Sequence[Sequence[Point]], style: Style, rng: random.Random) -> list[InkPath]:
    """White-out over the silhouette of the drawn routes."""
    if style.occlusion.mode != "whiteout":
        return []
    return whiteout(paths, style.occlusion, style.palette.white, style.line, rng, inset=WHITEOUT_INSET)


def solid_blacks(
    drawing: Drawing, paths: Sequence[Sequence[Point]], style: Style, rng: random.Random
) -> list[InkPath]:
    """Each fill: a scribble across the band between the drawn paths of its two routes,
    then shine strokes on top. `paths` are in the order of `drawing.routes`."""
    if style.fills.solid_black == "none":
        return []
    by_id = {route.id: path for route, path in zip(drawing.routes, paths)}
    ink, white = style.palette.ink, style.palette.white
    result: list[InkPath] = []
    for fill in drawing.fills:
        a = list(by_id[fill.between[0]])
        b = same_direction(a, by_id[fill.between[1]])
        result += scribble_between(a, b, style.fills, style.nib, style.pressure, ink, style.line, rng)
        result += shine_strokes(a, b, style.fills, style.nib, style.pressure, white, style.line, rng)
    return result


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


def follow_drawing(subject: Subject, subjects: Sequence[Subject], style: Style) -> Subject:
    """A shadow with `follows`, moved (and stretched sideways) with the feet of that drawing
    from where the scene put them to where the style's proportions do. Others unchanged."""
    if not isinstance(subject, Shadow) or subject.follows is None:
        return subject
    drawing = next(s for s in subjects if isinstance(s, Drawing) and s.id == subject.follows)
    before = feet([m for route in drawing.routes for m in route.points])
    after = feet([m for route in transform_routes(drawing.routes, style.proportions) for m in route.points])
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
