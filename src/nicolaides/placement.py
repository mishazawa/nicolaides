"""Move and resize a whole subject: the scene keys `offset` and `scale`.

A subject is composed in its own coordinates and then placed: every coordinate is
multiplied by `scale` (about the canvas origin) and moved by `offset`. Sizes in px (a
shadow's width, a text's size, a white route's width) scale too; a fill's `gap` and `dot`
do not, so tone stays as dense as the style draws it.
"""

import dataclasses

from .base_types import Landmark, Point
from .scene_types import Box, Bubble, Drawing, Figure, Frame, Route, Shadow, Subject, Text, ToneZone


def place_subject(subject: Subject, offset: Point, scale: float) -> Subject:
    """The subject scaled by `scale`, then moved by `offset`."""
    if offset == (0.0, 0.0) and scale == 1.0:
        return subject
    if isinstance(subject, Drawing):
        routes = tuple(place_route(route, offset, scale) for route in subject.routes)
        return dataclasses.replace(subject, routes=routes)
    if isinstance(subject, Figure):
        joints = {name: place_point(point, offset, scale) for name, point in subject.joints.items()}
        routes = tuple(place_route(route, offset, scale) for route in subject.routes)
        return dataclasses.replace(subject, joints=joints, head_px=subject.head_px * scale, routes=routes)
    if isinstance(subject, Shadow):
        return dataclasses.replace(
            subject, points=place_marks(subject.points, offset, scale), width=subject.width * scale
        )
    if isinstance(subject, ToneZone):
        return dataclasses.replace(subject, points=place_marks(subject.points, offset, scale))
    if isinstance(subject, Bubble):
        return dataclasses.replace(
            subject, box=place_box(subject.box, offset, scale), tail=place_point(subject.tail, offset, scale)
        )
    if isinstance(subject, Text):
        size = None if subject.size is None else subject.size * scale
        return dataclasses.replace(subject, at=place_point(subject.at, offset, scale), size=size)
    if isinstance(subject, Frame):
        box = None if subject.box is None else place_box(subject.box, offset, scale)
        return dataclasses.replace(subject, box=box)
    raise TypeError(f"unknown subject {subject!r}")


def place_route(route: Route, offset: Point, scale: float) -> Route:
    width = None if route.width is None else route.width * scale
    return dataclasses.replace(route, points=place_marks(route.points, offset, scale), width=width)


def place_marks(marks: tuple[Landmark, ...], offset: Point, scale: float) -> tuple[Landmark, ...]:
    return tuple(dataclasses.replace(m, x=m.x * scale + offset[0], y=m.y * scale + offset[1]) for m in marks)


def place_point(point: Point, offset: Point, scale: float) -> Point:
    return (point[0] * scale + offset[0], point[1] * scale + offset[1])


def place_box(box: Box, offset: Point, scale: float) -> Box:
    x0, y0 = place_point((box[0], box[1]), offset, scale)
    x1, y1 = place_point((box[2], box[3]), offset, scale)
    return (x0, y0, x1, y1)
