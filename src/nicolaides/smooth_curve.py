"""Round a route's bends: extra landmarks along a smooth curve through the given ones.

A firmly steered hand goes almost straight from landmark to landmark, so a round form given
as a few points comes out as a polygon. `smooth = true` on a route puts passing landmarks
(`Landmark.passing`) on a Catmull-Rom curve between them. The hand still draws the line:
passing landmarks only show it the way, and carry no miss or blind drift of their own.
A turn sharper than `CORNER` stays a corner, so a box keeps its corners and a doubled-back
line still lifts the pen in `free` continuity.
"""

import math
from collections.abc import Sequence

from .base_types import Landmark, Point

SPACING = 9.0  # px between landmarks on the curve
SMALL_SPACING = 4.0  # ... between landmarks closer than that, so a small ring is not a polygon
SMALL_PIECES = 3
CORNER = math.radians(75)  # a sharper turn is meant as a corner
CLOSED = 1.0  # px: a route that ends this close to its start is a closed form


def smooth_landmarks(marks: Sequence[Landmark]) -> tuple[Landmark, ...]:
    """`marks` with passing landmarks between them. The given landmarks are all kept."""
    count = len(marks)
    if count < 3:
        return tuple(marks)
    closed = distance(marks[0], marks[-1]) < CLOSED
    result = [marks[0]]
    for i in range(count - 1):
        start, end = marks[i], marks[i + 1]
        before = neighbour(marks, i, -1, closed)
        after = neighbour(marks, i + 1, 1, closed)
        result += passing_landmarks(before, start, end, after)
        result.append(end)
    return tuple(result)


def neighbour(marks: Sequence[Landmark], i: int, direction: int, closed: bool) -> Landmark:
    """The landmark that shapes the curve beyond landmark `i`; landmark `i` itself at an open
    end or a corner, which lets the curve leave it in any direction."""
    last = len(marks) - 1
    previous, following = i - 1, i + 1
    if closed and i in (0, last):
        previous, following = last - 1, 1
    if previous < 0 or following > last:
        return marks[i]
    if turn(marks[previous], marks[i], marks[following]) > CORNER:
        return marks[i]
    return marks[previous] if direction < 0 else marks[following]


def passing_landmarks(before: Landmark, start: Landmark, end: Landmark, after: Landmark) -> list[Landmark]:
    """Landmarks about `SPACING` px apart (closer on a short piece) on the curve from `start` to `end`, ends left out."""
    length = distance(start, end)
    pieces = max(int(length / SPACING), min(SMALL_PIECES, int(length / SMALL_SPACING)))
    marks = []
    for k in range(1, pieces):
        t = k / pieces
        x = curve_value(before.x, start.x, end.x, after.x, t)
        y = curve_value(before.y, start.y, end.y, after.y, t)
        marks.append(Landmark(x, y, start.detail + (end.detail - start.detail) * t, passing=True))
    return marks


def curve_value(before: float, start: float, end: float, after: float, t: float) -> float:
    """One coordinate of the Catmull-Rom curve from `start` (t = 0) to `end` (t = 1)."""
    slope = end - before
    bend = 2 * before - 5 * start + 4 * end - after
    twist = 3 * start - before - 3 * end + after
    return 0.5 * (2 * start + slope * t + bend * t**2 + twist * t**3)


def turn(a: Landmark, b: Landmark, c: Landmark) -> float:
    """How far a -> b turns to go on to c, in radians (0 = straight on)."""
    first = math.atan2(b.y - a.y, b.x - a.x)
    second = math.atan2(c.y - b.y, c.x - b.x)
    return abs((second - first + math.pi) % (2 * math.pi) - math.pi)


def distance(a: Landmark, b: Landmark) -> float:
    start: Point = (a.x, a.y)
    return math.dist(start, (b.x, b.y))
