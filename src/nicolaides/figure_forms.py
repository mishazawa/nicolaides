"""The solid pieces a figure is built from, before they become routes.

A form is a closed outline (what it hides of the forms behind it) and the lines that are
actually drawn of it, all as plain points. figure.py puts the forms in depth order, cuts
the hidden stretches out of the lines and turns the rest into routes for the hand.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from .base_types import Point
from .plane import add, dot, length, mix, sub, turned, unit

MITRE = 1.3  # at a bend an edge stands off the joint by at most this × the half width


@dataclass(frozen=True)
class FormLine:
    id: str
    points: tuple[Point, ...]
    part: str = "body"  # which of the style's proportions moves it
    smooth: bool = True
    detail: float = 0.3
    under: tuple[str, ...] = ()  # body parts that hide this line even when they are behind


@dataclass(frozen=True)
class Form:
    id: str
    outline: tuple[Point, ...]
    lines: tuple[FormLine, ...] = ()
    part: str = "body"


Station = tuple[Point, float]  # a point on a limb's axis and the half width there


def tube_edges(stations: Sequence[Station]) -> tuple[list[Point], list[Point]]:
    """The two edges of a limb whose axis runs through `stations`: one on the side the
    axis's direction turns to (`plane.turned`), one on the other. Where the axis bends
    back by more than a right angle (a folded knee or elbow) the outer edge goes round the
    joint and the inner edge makes one crease."""
    first: list[Point] = []
    second: list[Point] = []
    last = len(stations) - 1
    for i, (point, half) in enumerate(stations):
        into = unit(sub(point, stations[i - 1][0])) if i > 0 else unit(sub(stations[1][0], point))
        out = unit(sub(stations[i + 1][0], point)) if i < last else into
        across_in, across_out = turned(into), turned(out)
        if dot(into, out) < 0:
            tip = unit(sub(into, out))  # points out of the fold
            crease = add(point, tip, -half * min(MITRE, 1.0 / max(abs(dot(tip, across_in)), 1e-6)))
            outer, inner = (first, second) if dot(across_in, tip) > 0 else (second, first)
            sign = 1.0 if outer is first else -1.0
            outer += [add(point, across_in, sign * half), add(point, tip, half), add(point, across_out, sign * half)]
            inner.append(crease)
            continue
        across = unit(add(across_in, across_out), across_in)
        reach = half / max(dot(across, across_in), 1.0 / MITRE)
        first.append(add(point, across, reach))
        second.append(add(point, across, -reach))
    return first, second


def tube_outline(stations: Sequence[Station], first: Sequence[Point], second: Sequence[Point]) -> tuple[Point, ...]:
    """The closed outline of a limb: down one edge, back up the other, round its root."""
    root, half = stations[0]
    back = unit(sub(root, stations[1][0]))
    across = turned(back)
    cap = [
        add(add(root, back, 0.7 * half), across, 0.7 * half),
        add(root, back, half),
        add(add(root, back, 0.7 * half), across, -0.7 * half),
    ]
    return (*first, *reversed(second), *cap)


def stations_between(start: Point, end: Point, shares: Sequence[float], halves: Sequence[float]) -> list[Station]:
    """Stations at `shares` of the way from start to end, with the given half widths."""
    return [(mix(start, end, share), half) for share, half in zip(shares, halves)]


def without_start(points: Sequence[Point], distance: float) -> list[Point]:
    """`points` with the first `distance` px of the line left out."""
    left = distance
    for i, (a, b) in enumerate(zip(points, points[1:])):
        step = length(sub(b, a))
        if step > left:
            return [mix(a, b, left / step), *points[i + 1:]]
        left -= step
    return list(points[-2:])
