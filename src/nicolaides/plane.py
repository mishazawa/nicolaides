"""Small 2D vector helpers for code that builds landmarks from other landmarks."""

import math

from .base_types import Point


def add(a: Point, b: Point, times: float = 1.0) -> Point:
    """a + b × times."""
    return (a[0] + b[0] * times, a[1] + b[1] * times)


def sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def mix(a: Point, b: Point, t: float) -> Point:
    """The point at share `t` of the way from a to b."""
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def length(v: Point) -> float:
    return math.hypot(v[0], v[1])


def unit(v: Point, fallback: Point = (0.0, 1.0)) -> Point:
    """`v` at length 1; `fallback` when `v` has no direction."""
    size = length(v)
    if size < 1e-9:
        return fallback
    return (v[0] / size, v[1] / size)


def turned(v: Point) -> Point:
    """`v` turned a quarter: on screen (y down), down becomes right."""
    return (v[1], -v[0])


def frame_point(origin: Point, along: Point, across: Point, a: float, b: float) -> Point:
    """origin + along × a + across × b."""
    return (origin[0] + along[0] * a + across[0] * b, origin[1] + along[1] * a + across[1] * b)
