"""The `bristle` nib: a brush whose hairs each leave their own thin line.

One pen stroke becomes several lines side by side across the nib's width. Every bristle
follows the path the hand drew (hard rule 1) at its own sideways offset, wanders a little,
presses with its own weight, touches the paper a little after the stroke starts and leaves
it a little before the end, and runs dry: it breaks off and comes back. Gaps are more
likely where the hand presses lightly and where it moves fast, and towards the end of a
stroke longer than the ink the brush carries (`nib.bristle_load`). Where the line is so
thin that the bristles are closer than a hair (fine work with `nib.fine_width`), the brush
is on its tip: the hairs close into one solid line.

This module only works out where each bristle is on the paper: `bristle_lines` returns
(points, half widths) per unbroken run, and `ink.py` turns every run into chunked polygons
like any other line.
"""

import math
import random
from collections.abc import Sequence

from .base_types import Point
from .pen_dots import corner_places, distances_along
from .style_types import Nib

BristleLine = tuple[list[Point], list[float]]  # points of one unbroken run, half width at each

STREAK = 22.0  # px along the stroke over which a bristle's ink, weight and wander change
SPEEDUP = 30.0  # px from a stop (an end, a corner) until the hand is at full speed
COVER = 1.3  # a bristle's width × its share of the nib: above 1, wet neighbours merge
SIDE_JITTER = 0.3  # × the gap between bristles: how unevenly they sit across the nib
WANDER = 0.3  # × the gap between bristles: how far one wanders sideways
WEIGHT_SWING = 0.3  # a bristle's own pressure changes its width by up to this share
THINNEST = 0.25  # × the even width: no bristle is thinner than this
HAIR = 0.5  # px: the width of one hair; a line on the tip of the brush closes into solid ink
TIP_PITCH = 0.8  # px between bristles under which the brush is on its tip and does not run dry
RAGGED_END = 2.5  # × the widest line width: bristles touch down / lift within this of an end
RAGGED_SHARE = 0.25  # ... but never further in than this share of the stroke
DRY_ALWAYS = 0.2  # chance of a gap at dryness 1: anywhere,
DRY_LIGHT = 0.45  # ... more at the lightest pressure,
DRY_FAST = 0.45  # ... more at full speed
LOAD_RANDOM = (0.6, 1.4)  # every bristle carries this much of `bristle_load`
RUN_OUT = 0.6  # × its load: over this distance a bristle goes from wet to empty
RUN_END = 3  # points over which a bristle thins where it leaves or meets the paper
MIN_RUN = 3  # points: a shorter touch leaves no mark
MAX_COUNT_FACTOR = 2.0  # a wider line has more bristles, up to this many times `nib.bristles`
NORMAL_SPAN = 2  # the sideways direction is measured over i-2 .. i+2


def bristles_for(nib: Nib, width: float | None) -> int:
    """How many bristles touch the paper in a line `width` px wide: `nib.bristles` at
    `base_width`, fewer in a thinner line (a hatching stroke, a letter), at least one."""
    if width is None or nib.base_width <= 0:
        return max(1, nib.bristles)
    share = min(MAX_COUNT_FACTOR, width / nib.base_width)
    return max(1, round(nib.bristles * share))


def bristle_lines(
    points: Sequence[Point],
    half_widths: Sequence[float],
    pressures: Sequence[float],
    count: int,
    nib: Nib,
    rng: random.Random,
) -> list[BristleLine]:
    """The lines `count` bristles leave along a hand path.

    `half_widths` is the solid line's half width at every point and `pressures` the hand's
    pressure there, from 0 (lightest) to 1 (heaviest).
    """
    n = len(points)
    travelled = distances_along(points)
    length = travelled[-1]
    if n < 2 or length <= 0:
        return []
    sides = side_directions(points)
    speeds = hand_speeds(points, travelled)
    knot_every = max(2, round(STREAK / (length / (n - 1))))
    ragged = min(RAGGED_END * 2 * max(half_widths), RAGGED_SHARE * length)
    lines: list[BristleLine] = []
    for k in range(count):
        side = (2 * k + 1) / count - 1 + rng.uniform(-SIDE_JITTER, SIDE_JITTER) * 2 / count
        size = max(THINNEST, 1 + rng.gauss(0, nib.bristle_variation))
        thirst = max(0.0, 1 + rng.gauss(0, nib.bristle_variation))
        load = nib.bristle_load * rng.uniform(*LOAD_RANDOM)
        first = rng.uniform(0, ragged) * abs(side)  # the middle of the brush touches first
        last = length - rng.uniform(0, ragged) * abs(side)
        wander = smooth_noise(n, knot_every, rng, -1.0, 1.0)
        weight = smooth_noise(n, knot_every, rng, -1.0, 1.0)
        wetness = smooth_noise(n, knot_every, rng, 0.0, 1.0)
        run_points: list[Point] = []
        run_widths: list[float] = []
        for i in range(n):
            pitch = 2 * half_widths[i] / count
            dry = nib.bristle_dryness * thirst * min(1.0, pitch / TIP_PITCH) * (
                DRY_ALWAYS + DRY_LIGHT * (1 - pressures[i]) + DRY_FAST * speeds[i]
            )
            if load > 0:
                dry += min(1.0, max(0.0, (travelled[i] - load) / (RUN_OUT * load)))
            if first <= travelled[i] <= last and wetness[i] >= dry:
                fan = 1 + nib.bristle_spread * pressures[i]
                offset = side * half_widths[i] * fan + wander[i] * WANDER * pitch * fan
                x, y = points[i]
                run_points.append((x + sides[i][0] * offset, y + sides[i][1] * offset))
                width = pitch * COVER * size * (1 + WEIGHT_SWING * weight[i])
                run_widths.append(max(width, min(HAIR, 2 * half_widths[i])) / 2)
                continue
            lines += finished_run(run_points, run_widths)
            run_points, run_widths = [], []
        lines += finished_run(run_points, run_widths)
    return lines


def finished_run(points: list[Point], widths: list[float]) -> list[BristleLine]:
    """One unbroken touch of a bristle, thinned at both ends; nothing if it is too short."""
    count = len(points)
    if count < MIN_RUN:
        return []
    thinned = []
    for j, width in enumerate(widths):
        from_end = min(j, count - 1 - j)
        thinned.append(width * min(1.0, (from_end + 1) / (RUN_END + 1)))
    return [(points, thinned)]


def smooth_noise(count: int, knot_every: int, rng: random.Random, low: float, high: float) -> list[float]:
    """`count` values that change slowly: random in low..high every `knot_every` steps,
    eased from one to the next."""
    knots = [rng.uniform(low, high) for _ in range((count - 1) // knot_every + 2)]
    values = []
    for i in range(count):
        k, step = divmod(i, knot_every)
        t = step / knot_every
        ease = t * t * (3 - 2 * t)
        values.append(knots[k] + (knots[k + 1] - knots[k]) * ease)
    return values


def hand_speeds(points: Sequence[Point], travelled: Sequence[float]) -> list[float]:
    """The hand's speed at every point, 0..1: it stops at both ends and at corners and is
    at full speed `SPEEDUP` px away from them."""
    stops = sorted([0.0, travelled[-1], *corner_places(points, travelled)])
    speeds = []
    nearest = 0
    for position in travelled:
        while nearest < len(stops) - 1 and abs(stops[nearest + 1] - position) <= abs(stops[nearest] - position):
            nearest += 1
        speed = min(1.0, abs(position - stops[nearest]) / SPEEDUP)
        speeds.append(speed * speed * (3 - 2 * speed))
    return speeds


def side_directions(points: Sequence[Point]) -> list[Point]:
    """The unit vector across the path at every point, measured over a few steps so that
    bristles do not jitter with every step of the hand."""
    last = len(points) - 1
    sides = []
    for i in range(len(points)):
        a = points[max(0, i - NORMAL_SPAN)]
        b = points[min(last, i + NORMAL_SPAN)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1.0
        sides.append((-dy / length, dx / length))
    return sides
