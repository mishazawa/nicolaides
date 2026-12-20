"""Landmark routes for the frame and the speech bubble.

They are only routes for the hand (hard rule 1): the hand decides what the line looks like.

- `frame_route`: one lap around the box, overshooting a little at the corners and running
  on past its start (the frame of prototypes/oneline2.py, scaled to any box).
- `frame_sides`: four separate strokes, one per side, each starting before its corner and
  running past the next (the panel border of prototypes/brushonly.py).
- `bubble_route`: a loop around the inside of the bubble's box, clockwise from the top, with
  a detour out to the tail tip and back; outline + tail are one line (both prototypes).
"""

import math
import random

from .base_types import Landmark, Point
from .hand import DEFAULT_DETAIL
from .scene_types import Box, Bubble

FRAME_DETAIL = 0.3
# one lap, landmarks as (fraction of width, fraction of height, px dx, px dy) from the top left
FRAME_LAP = (
    (0.0, 0.0, 6, 18), (0.0, 0.0, 2, 2), (0.42, 0.0, 0, 5), (1.0, 0.0, -3, 0), (1.0, 0.285, 2, 0),
    (1.0, 1.0, -4, 0), (0.42, 1.0, 0, -4), (0.0, 1.0, 2, 2), (0.0, 0.5, 0, 0), (0.0, 0.0, 4, 28),
    (0.0, 0.0, 18, 4),
)
FRAME_JITTER = 3.0  # px of random shift per lap landmark
FRAME_CORNER_RUN = (6.0, 8.0)  # four sides: px a stroke starts before / ends past its corners

BUBBLE_STEPS = 10  # landmarks around the loop
BUBBLE_ROUNDNESS = 2.6  # superellipse exponent: 2 = ellipse, higher = boxier
BUBBLE_TAIL_HALF_ANGLE = math.radians(12)  # tail base, each side of the tail direction
BUBBLE_TAIL_CLEAR = math.radians(26)  # loop landmarks this close to the tail are left out
BUBBLE_OVERLAP = math.radians(12)  # the loop runs on past its start
BUBBLE_JITTER = 0.03  # × radius, per landmark


def frame_route(box: Box, rng: random.Random) -> list[Landmark]:
    """One lap around the box, overshooting a little at the corners."""
    x0, y0, x1, y1 = box
    marks = []
    for fx, fy, dx, dy in FRAME_LAP:
        x = x0 + (x1 - x0) * fx + dx + rng.uniform(-FRAME_JITTER, FRAME_JITTER)
        y = y0 + (y1 - y0) * fy + dy + rng.uniform(-FRAME_JITTER, FRAME_JITTER)
        marks.append(Landmark(x, y, FRAME_DETAIL))
    return marks


def frame_sides(box: Box) -> list[list[Landmark]]:
    """Four strokes (start, middle, end), one per side, overshooting at the corners."""
    x0, y0, x1, y1 = box
    before, past = FRAME_CORNER_RUN
    sides = (
        ((x0 - before, y0), (x1 + past, y0 + 1)),
        ((x1, y0 - before), (x1 - 1, y1 + past)),
        ((x1 + before, y1), (x0 - past, y1 - 1)),
        ((x0, y1 + before), (x0 + 1, y0 - past)),
    )
    strokes = []
    for start, end in sides:
        middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        strokes.append([Landmark(p[0], p[1], FRAME_DETAIL) for p in (start, middle, end)])
    return strokes


def bubble_route(bubble: Bubble, rng: random.Random) -> list[Landmark]:
    """The bubble's outline with its tail, as one route."""
    x0, y0, x1, y1 = bubble.box
    center = ((x0 + x1) / 2, (y0 + y1) / 2)
    radii = ((x1 - x0) / 2, (y1 - y0) / 2)
    tail_angle = math.atan2(bubble.tail[1] - center[1], bubble.tail[0] - center[0])
    start = -math.pi / 2
    tail_at = (tail_angle - start) % (2 * math.pi)  # how far around the loop the tail is
    marks: list[Landmark] = []
    tail_done = False
    for k in range(BUBBLE_STEPS + 1):
        around = 2 * math.pi * k / BUBBLE_STEPS
        if not tail_done and around > tail_at:
            marks += tail_detour(center, radii, tail_angle, bubble.tail, rng)
            tail_done = True
        if abs(around - tail_at) < BUBBLE_TAIL_CLEAR:
            continue
        marks.append(loop_mark(center, radii, start + around, rng))
    if not tail_done:
        marks += tail_detour(center, radii, tail_angle, bubble.tail, rng)
    marks.append(loop_mark(center, radii, start + BUBBLE_OVERLAP, rng))
    return marks


def tail_detour(
    center: Point, radii: tuple[float, float], tail_angle: float, tip: Point, rng: random.Random
) -> list[Landmark]:
    """Out of the loop on one side of the tail direction, to the tip, back on the other."""
    return [
        loop_mark(center, radii, tail_angle - BUBBLE_TAIL_HALF_ANGLE, rng),
        Landmark(tip[0], tip[1], DEFAULT_DETAIL),
        loop_mark(center, radii, tail_angle + BUBBLE_TAIL_HALF_ANGLE, rng),
    ]


def loop_mark(center: Point, radii: tuple[float, float], angle: float, rng: random.Random) -> Landmark:
    """A point on the superellipse inside the box, at `angle` from its center."""
    c, s = math.cos(angle), math.sin(angle)
    power = 2 / BUBBLE_ROUNDNESS
    rx = radii[0] * (1 + rng.uniform(-BUBBLE_JITTER, BUBBLE_JITTER))
    ry = radii[1] * (1 + rng.uniform(-BUBBLE_JITTER, BUBBLE_JITTER))
    x = center[0] + rx * math.copysign(abs(c) ** power, c)
    y = center[1] + ry * math.copysign(abs(s) ** power, s)
    return Landmark(x, y, DEFAULT_DETAIL)
