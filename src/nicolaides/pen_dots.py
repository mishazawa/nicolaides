"""The `dots` nib: a pen that touches the paper at an even rhythm while the hand changes speed.

The hand slows down at the ends of a line, at corners and wherever it hesitates, and runs
fast along the long edges between them. At an even rhythm a slow pen leaves touches so close
that they merge into a dark line, and a fast one leaves separate dots. Every touch is a short
piece of the path the hand drew (hard rule 1), as wide as the line is there.
"""

import math
import random
from collections.abc import Sequence

from .base_types import InkPath, Point
from .style_types import Nib

CORNER_SPAN = 4  # steps before and after a point over which its turn is measured
CORNER_TURN = 0.55  # rad: a turn sharper than this makes the hand slow down
GAP_RANDOM = (0.8, 1.2)  # the rhythm is even, not mechanical
SIDE_MISS = 0.12  # x width: sd of a touch landing beside the path
MIN_GAP = 0.2  # px: the rhythm never stands still
TOUCH_LENGTH = (0.8, 1.3)  # x width: how long a touch is along the path

# Outline of a touch as (along x half length, across x half width): a blunt, slightly uneven tip.
TOUCH_OUTLINE = (
    (-1.0, -0.6), (-0.5, -1.0), (0.6, -1.0), (1.0, -0.4),
    (1.0, 0.5), (0.5, 1.0), (-0.6, 1.0), (-1.0, 0.5),
)


def dot_marks(
    points: Sequence[Point], half_widths: Sequence[float], nib: Nib, color: str, opacity: float, rng: random.Random
) -> list[InkPath]:
    """The pen's touches along a hand path, one small polygon each."""
    travelled = distances_along(points)
    slow_places = stops(points, travelled, nib, rng)
    marks = []
    index = 0
    position = 0.0
    while position <= travelled[-1]:
        while index < len(points) - 2 and travelled[index + 1] < position:
            index += 1
        marks.append(touch(points, travelled, index, position, half_widths[index], color, opacity, rng))
        position += gap_at(position, slow_places, nib) * rng.uniform(*GAP_RANDOM)
    return marks


def distances_along(points: Sequence[Point]) -> list[float]:
    """Distance travelled from the start of the path to every point."""
    total = 0.0
    result = [0.0]
    for a, b in zip(points, points[1:]):
        total += math.dist(a, b)
        result.append(total)
    return result


def stops(points: Sequence[Point], travelled: Sequence[float], nib: Nib, rng: random.Random) -> list[float]:
    """Where along the path the hand almost stops: both ends, corners, and random hesitations."""
    places = [0.0, travelled[-1], *corner_places(points, travelled)]
    if nib.dot_hesitation > 0:
        place = rng.expovariate(1 / nib.dot_hesitation)
        while place < travelled[-1]:
            places.append(place)
            place += rng.expovariate(1 / nib.dot_hesitation)
    return sorted(places)


def corner_places(points: Sequence[Point], travelled: Sequence[float]) -> list[float]:
    """Distance along the path of every point where it turns sharply enough to slow the hand."""
    places = []
    for i in range(CORNER_SPAN, len(points) - CORNER_SPAN):
        before, here, after = points[i - CORNER_SPAN], points[i], points[i + CORNER_SPAN]
        turn = math.atan2(after[1] - here[1], after[0] - here[0]) - math.atan2(here[1] - before[1], here[0] - before[0])
        if abs((turn + math.pi) % (2 * math.pi) - math.pi) > CORNER_TURN:
            places.append(travelled[i])
    return places


def gap_at(position: float, slow_places: Sequence[float], nib: Nib) -> float:
    """Distance to the next touch: `dot_gap[0]` at a stop, `dot_gap[1]` at full speed."""
    slow, fast = nib.dot_gap
    away = min(abs(position - place) for place in slow_places)
    speed = min(1.0, away / nib.dot_speedup) if nib.dot_speedup > 0 else 1.0
    return max(MIN_GAP, slow + (fast - slow) * speed * speed * (3 - 2 * speed))


def touch(
    points: Sequence[Point], travelled: Sequence[float], index: int, position: float, half_width: float,
    color: str, opacity: float, rng: random.Random,
) -> InkPath:
    """One touch: a short piece of the path around `position`, a little beside it."""
    a, b = points[index], points[index + 1]
    length = travelled[index + 1] - travelled[index] or 1.0
    along = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    across = (-along[1], along[0])
    miss = rng.gauss(0, SIDE_MISS * 2 * half_width)
    step = position - travelled[index]
    x = a[0] + along[0] * step + across[0] * miss
    y = a[1] + along[1] * step + across[1] * miss
    reach = half_width * rng.uniform(*TOUCH_LENGTH)
    outline = tuple(
        (x + along[0] * u * reach + across[0] * v * half_width, y + along[1] * u * reach + across[1] * v * half_width)
        for u, v in TOUCH_OUTLINE
    )
    return InkPath(outline, color, opacity)
