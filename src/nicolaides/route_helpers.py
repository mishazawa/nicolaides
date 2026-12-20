"""Route helpers: shapes an agent would struggle to list by hand, expanded into landmarks.

They are only landmark routes for the hand (rule 1), never drawn as geometry.
"""

import math

from .base_types import Landmark, Point

SPIRAL_DETAIL = 0.9
ZIGZAG_DETAIL = 0.3


def spiral(
    center: Point, radius: float, turns: float = 3.5, detail: float = SPIRAL_DETAIL
) -> tuple[Landmark, ...]:
    """An inward spiral (eyes, curls), as `spiral` in prototypes/oneline2.py.

    8 landmarks per turn, 0.8 rad apart, radius shrinking to 15%, slightly taller than wide.
    """
    cx, cy = center
    count = max(2, int(turns * 8))
    landmarks = []
    for k in range(count):
        shrink = 1 - k / count * 0.85
        x = cx + math.cos(k * 0.8) * radius * shrink
        y = cy + math.sin(k * 0.8) * radius * 1.1 * shrink
        landmarks.append(Landmark(x, y, detail))
    return tuple(landmarks)


def zigzag(
    start: Point, end: Point, width: float, count: int, detail: float = ZIGZAG_DETAIL
) -> tuple[Landmark, ...]:
    """A zigzag travelling from `start` to `end`, swinging width/2 to either side.

    `count` is the number of swings (segments), so there are count + 1 landmarks.
    The dog's shadow in oneline2.py is start=(365, 852), end=(365, 866), width=230, count=15.
    """
    (x0, y0), (x1, y1) = start, end
    length = math.hypot(x1 - x0, y1 - y0)
    # unit normal to the travel direction; a zero-length zigzag swings horizontally
    nx, ny = (-(y1 - y0) / length, (x1 - x0) / length) if length > 0 else (1.0, 0.0)
    steps = max(1, count)
    landmarks = []
    for i in range(steps + 1):
        t = i / steps
        side = 1 if i % 2 == 0 else -1
        x = x0 + (x1 - x0) * t + nx * side * width / 2
        y = y0 + (y1 - y0) * t + ny * side * width / 2
        landmarks.append(Landmark(x, y, detail))
    return tuple(landmarks)
