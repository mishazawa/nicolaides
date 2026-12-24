"""Deliberately wrong proportions: per-part transforms of a drawing's routes.

Ported from `head_t`, `earR_t` and `body_t` in prototypes/oneline2.py, with the hardcoded
centers replaced by centers measured from the routes themselves:

- `head` routes: scaled by `head_scale` about the center of all head routes, rotated by
  `head_tilt` degrees, lifted by `head_lift` px.
- `eye` routes: move with the head (same transform).
- `body` routes: scaled by `body_scale` (x, y) from the top center of all body routes.
- `limb` routes: move with the body (same transform, so they stay attached), then are
  stretched in y by `limb_length` from their own top.
- routes without a part are not moved by the transforms above.
- `warp`: every route of the drawing, with a part or not, is then bent by one smooth
  displacement of the whole drawing (`warp` px far, in bulges about `warp_size` px across).
  Because the displacement is continuous, lines that met still meet: sizes and angles swim,
  nothing comes apart. Its shape is random per drawing and fixed by the seed (`warp_key`).
Neutral values (scales 1, tilt 0, lift 0, warp 0) leave every route as is.

A style never singles out one part (an ear, an eye): what makes one picture's ear longer
belongs in that scene's landmarks.
"""

import dataclasses
import math
import random
from collections.abc import Callable, Sequence

from .base_types import Point
from .scene_types import Route
from .style_types import Proportions

WARP_WAVES = 3  # sine waves summed per axis: enough to hide the regularity of one wave
WARP_FREQUENCY = (0.6, 1.7)  # each wave's frequency, x 2 pi / warp_size

Transform = Callable[[Point], Point]


def transform_routes(routes: Sequence[Route], props: Proportions, warp_key: str = "") -> tuple[Route, ...]:
    """The routes with the style's proportions applied (see module docstring).

    `warp_key` seeds the warp's shape; the same key gives the same warp, so every caller
    that passes a drawing's key sees the drawing bent the same way."""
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
        result.append(moved)
    if props.warp == 0.0:
        return tuple(result)
    bend = warp_transform(props, random.Random(warp_key))
    return tuple(map_route(route, bend) for route in result)


def warp_transform(props: Proportions, rng: random.Random) -> Transform:
    """A smooth displacement of the plane: a few sine waves per axis with random direction,
    frequency and phase. A point moves at most `warp` px; points close together move
    together, so forms change size and lean without tearing."""
    waves_x = [random_wave(props.warp_size, rng) for _ in range(WARP_WAVES)]
    waves_y = [random_wave(props.warp_size, rng) for _ in range(WARP_WAVES)]

    def move(point: Point) -> Point:
        return (
            point[0] + props.warp * wave_sum(waves_x, point),
            point[1] + props.warp * wave_sum(waves_y, point),
        )

    return move


def random_wave(size: float, rng: random.Random) -> tuple[float, float, float]:
    """(x frequency, y frequency, phase) of one wave whose bulges are about `size` px across."""
    frequency = rng.uniform(*WARP_FREQUENCY) * 2 * math.pi / size
    direction = rng.uniform(0, 2 * math.pi)
    return (frequency * math.cos(direction), frequency * math.sin(direction), rng.uniform(0, 2 * math.pi))


def wave_sum(waves: Sequence[tuple[float, float, float]], point: Point) -> float:
    """The mean of the waves at `point`, in -1..1."""
    total = 0.0
    for fx, fy, phase in waves:
        total += math.sin(fx * point[0] + fy * point[1] + phase)
    return total / len(waves)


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


def map_route(route: Route, move: Transform) -> Route:
    """The route with `move` applied to every landmark (detail kept)."""
    points = []
    for mark in route.points:
        x, y = move((mark.x, mark.y))
        points.append(dataclasses.replace(mark, x=x, y=y))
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
