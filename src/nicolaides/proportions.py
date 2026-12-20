"""Deliberately wrong proportions: per-part transforms of a drawing's routes.

Ported from `head_t`, `earR_t` and `body_t` in prototypes/oneline2.py, with the hardcoded
centers replaced by centers measured from the routes themselves:

- `head` routes: scaled by `head_scale` about the center of all head routes, rotated by
  `head_tilt` degrees, lifted by `head_lift` px.
- `eye` routes: move with the head (same transform). A `side = "right"` eye is then scaled
  by `eye_size_ratio` about its own center.
- `body` routes: scaled by `body_scale` (x, y) from the top center of all body routes.
- `limb` routes: move with the body (same transform, so they stay attached), then are
  stretched in y by `limb_length` from their own top.
- `side = "right"` routes (any part except `eye`): stretched downward from their own top by
  `1 + asymmetry` and leaned outward by `0.18 × asymmetry` (oneline2: 1.45 and 0.08 with
  asymmetry 0.45): one ear droops far longer than the other.
- routes without a part are not transformed.
Neutral values (scales 1, tilt 0, lift 0, asymmetry 0, eye ratio 1) leave every route as is.
"""

import dataclasses
import math
from collections.abc import Callable, Sequence

from .base_types import Landmark, Point
from .scene_types import Route
from .style_types import Proportions

LEAN_PER_ASYMMETRY = 0.18

Transform = Callable[[Point], Point]


def transform_routes(routes: Sequence[Route], props: Proportions) -> tuple[Route, ...]:
    """The routes with the style's proportions applied per part (see module docstring)."""
    head_center = center_of([r for r in routes if r.part == "head"] or [r for r in routes if r.part == "eye"])
    body_anchor = top_center_of([r for r in routes if r.part == "body"])
    head = head_transform(head_center, props) if head_center and not neutral_head(props) else identity
    body = body_transform(body_anchor, props) if body_anchor and props.body_scale != (1.0, 1.0) else identity

    result = []
    for route in routes:
        if route.part in ("head", "eye"):
            moved = map_route(route, head)
        elif route.part in ("body", "limb"):
            moved = map_route(route, body)
        else:
            moved = route
        if route.part == "limb" and props.limb_length != 1.0:
            moved = stretch_down(moved, 0.0, props.limb_length)
        if route.side == "right" and route.part == "eye" and props.eye_size_ratio != 1.0:
            moved = scale_about_center(moved, props.eye_size_ratio)
        elif route.side == "right" and route.part not in (None, "eye") and props.asymmetry != 0.0:
            moved = stretch_down(moved, LEAN_PER_ASYMMETRY * props.asymmetry, 1 + props.asymmetry)
        result.append(moved)
    return tuple(result)


def neutral_head(props: Proportions) -> bool:
    return props.head_scale == 1.0 and props.head_tilt == 0.0 and props.head_lift == 0.0


def identity(point: Point) -> Point:
    return point


def head_transform(center: Point, props: Proportions) -> Transform:
    """Scale about `center`, tilt, then lift (oneline2 `head_t`)."""
    cx, cy = center
    angle = math.radians(props.head_tilt)
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    def move(point: Point) -> Point:
        dx = (point[0] - cx) * props.head_scale
        dy = (point[1] - cy) * props.head_scale
        return (cx + dx * cos_a - dy * sin_a, cy + dx * sin_a + dy * cos_a - props.head_lift)

    return move


def body_transform(anchor: Point, props: Proportions) -> Transform:
    """Scale by body_scale from the body's top center (oneline2 `body_t`)."""
    ax, ay = anchor
    sx, sy = props.body_scale

    def move(point: Point) -> Point:
        return (ax + (point[0] - ax) * sx, ay + (point[1] - ay) * sy)

    return move


def stretch_down(route: Route, lean: float, factor: float) -> Route:
    """Stretch a route in y from its own top by `factor`, leaning x by `lean` per px down
    (oneline2 `earR_t`)."""
    if not route.points:
        return route
    top = min(mark.y for mark in route.points)

    def move(point: Point) -> Point:
        below = point[1] - top
        return (point[0] + below * lean, top + below * factor)

    return map_route(route, move)


def scale_about_center(route: Route, factor: float) -> Route:
    """Scale a route about its own bounding-box center."""
    center = center_of([route])
    if center is None:
        return route
    cx, cy = center
    return map_route(route, lambda p: (cx + (p[0] - cx) * factor, cy + (p[1] - cy) * factor))


def map_route(route: Route, move: Transform) -> Route:
    """The route with `move` applied to every landmark (detail kept)."""
    points = []
    for mark in route.points:
        x, y = move((mark.x, mark.y))
        points.append(Landmark(x, y, mark.detail))
    return dataclasses.replace(route, points=tuple(points))


def bounds(routes: Sequence[Route]) -> tuple[float, float, float, float] | None:
    marks = [mark for route in routes for mark in route.points]
    if not marks:
        return None
    xs = [mark.x for mark in marks]
    ys = [mark.y for mark in marks]
    return (min(xs), min(ys), max(xs), max(ys))


def center_of(routes: Sequence[Route]) -> Point | None:
    """Center of the bounding box of all landmarks of `routes`."""
    box = bounds(routes)
    if box is None:
        return None
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def top_center_of(routes: Sequence[Route]) -> Point | None:
    """Middle of the top edge of the bounding box of all landmarks of `routes`."""
    box = bounds(routes)
    if box is None:
        return None
    return ((box[0] + box[2]) / 2, box[1])
