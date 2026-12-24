"""Hidden-line removal on landmarks: the pieces of a route that lie outside closed outlines.

A style without white-out cannot hide a line once it is drawn, so what is behind a nearer
form is cut out of the route before the hand sees it (hard rule 2). The cut is made on the
landmarks; the hand then draws each visible piece as a line of its own.
"""

import dataclasses
from collections.abc import Sequence

from .base_types import Landmark, Point

Outline = Sequence[Point]


def visible_pieces(
    marks: Sequence[Landmark], outlines: Sequence[Outline], shortest: float
) -> list[tuple[Landmark, ...]]:
    """The stretches of `marks` outside every outline, in order. A stretch shorter than
    `shortest` px is dropped: it would be a speck."""
    if not outlines or len(marks) < 2:
        return [tuple(marks)]
    pieces: list[list[Landmark]] = []
    current: list[Landmark] = []
    for start, end in zip(marks, marks[1:]):
        cuts = sorted({0.0, 1.0, *crossings(start, end, outlines)})
        for t0, t1 in zip(cuts, cuts[1:]):
            middle = point_between(start, end, (t0 + t1) / 2)
            if inside_any(middle, outlines):
                if current:
                    pieces.append(current)
                current = []
                continue
            if not current:
                current = [mark_between(start, end, t0)]
            current.append(mark_between(start, end, t1))
    if current:
        pieces.append(current)
    return [tuple(piece) for piece in pieces if piece_length(piece) >= shortest]


def crossings(start: Landmark, end: Landmark, outlines: Sequence[Outline]) -> list[float]:
    """Where the segment start -> end crosses an outline edge, as shares 0..1 of the segment."""
    found = []
    for outline in outlines:
        for a, b in zip(outline, [*outline[1:], outline[0]]):
            t = crossing((start.x, start.y), (end.x, end.y), a, b)
            if t is not None:
                found.append(t)
    return found


def crossing(p: Point, q: Point, a: Point, b: Point) -> float | None:
    """The share of p -> q at which it crosses the edge a -> b, None when it does not."""
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = b[0] - a[0], b[1] - a[1]
    cross = rx * sy - ry * sx
    if abs(cross) < 1e-12:
        return None
    t = ((a[0] - p[0]) * sy - (a[1] - p[1]) * sx) / cross
    along_edge = ((a[0] - p[0]) * ry - (a[1] - p[1]) * rx) / cross
    if 0.0 < t < 1.0 and 0.0 <= along_edge <= 1.0:
        return t
    return None


def inside_any(point: Point, outlines: Sequence[Outline]) -> bool:
    return any(inside(point, outline) for outline in outlines)


def inside(point: Point, outline: Outline) -> bool:
    """Is `point` inside the closed `outline`? (a ray to the right crosses it an odd number
    of times)"""
    x, y = point
    odd = False
    for a, b in zip(outline, [*outline[1:], outline[0]]):
        if (a[1] > y) != (b[1] > y):
            at = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if at > x:
                odd = not odd
    return odd


def point_between(start: Landmark, end: Landmark, t: float) -> Point:
    return (start.x + (end.x - start.x) * t, start.y + (end.y - start.y) * t)


def mark_between(start: Landmark, end: Landmark, t: float) -> Landmark:
    """The landmark at share `t` of start -> end; the ends themselves are kept as they are.
    A cut point is a real landmark (the line stops there), not a passing one."""
    if t <= 0.0:
        return start
    if t >= 1.0:
        return end
    x, y = point_between(start, end, t)
    return dataclasses.replace(start, x=x, y=y, detail=max(start.detail, end.detail), passing=False)


def piece_length(piece: Sequence[Landmark]) -> float:
    total = 0.0
    for a, b in zip(piece, piece[1:]):
        total += ((b.x - a.x) ** 2 + (b.y - a.y) ** 2) ** 0.5
    return total
