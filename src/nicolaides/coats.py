"""Coats of colour inside a region: `flat` (one even ink) and `glitter`.

Both cover the band between two edges (see region_fills.py) without gaps, unlike a scribble,
and both are hand strokes (hard rule 1):

- flat: horizontal strokes side by side, the same coat as the white-out of an outline, then
  one thin stroke along the region's edge, so the edge is a clean line and not the ends of
  the rows.
- glitter: a flat coat in the first of `palette.glitter`, then flecks scattered over it in
  the other colours, picked at random: about one every `gap` px, each a short stroke in a
  random direction, `size` px across give or take. A fleck that would leave the band is
  dropped. The flecks sit off their grid by up to half a gap, so no rows show.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from .base_types import InkPath, Point
from .fills import WHITEOUT_PRESSURE
from .hand import hand_path, landmarks_from_points
from .ink import ink_line
from .outline_cover import coat_outline
from .region_fills import MIN_GAP, Band, band_between, inside
from .style_types import Line, Nib, Pressure

FLAT_ROW = 1.5  # px between the strokes of a coat: narrow, so its edge follows the outline
FLAT_INSET = 0.3  # px a stroke stops short of the outline's line
EDGE_NIB = Nib(kind="round", base_width=1.8, end_taper=(0.0, 0.0))  # the stroke along the edge

FLECK_HAND = dict(step=0.9, noise=0.05, landmark_error=0.15, overshoot=(0.0, 0.0), blind=False)
FLECK_NIB = Nib(kind="round", end_taper=(0.3, 0.3))
FLECK_PRESSURE = Pressure(range=(0.8, 1.2), change_chance=1.0, smoothing=0.1)
FLECK_SIZE = (0.5, 1.3)  # each fleck's size × this
FLECK_WIDTH = 0.7  # ink width of a fleck, × its size


@dataclass(frozen=True)
class Flecks:
    """The flecks of one glitter fill, its scene values resolved against the style's defaults."""

    gap: float  # px between flecks
    size: float  # px across a fleck


def flat_between(
    a: Sequence[Point], b: Sequence[Point], color: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """An even coat of `color` over the band between edges `a` and `b` (same direction)."""
    band = band_between(a, b)
    if band is None:
        return []
    return coat(band, color, line, rng)


def coat(band: Band, color: str, line: Line, rng: random.Random) -> list[InkPath]:
    """The band painted in one colour, its edge cut in last."""
    rows = coat_outline(band.polygon, FLAT_ROW, color, line, rng, inset=FLAT_INSET)
    edge = [*band.polygon, band.polygon[0]]
    return rows + ink_line(edge, EDGE_NIB, WHITEOUT_PRESSURE, color, rng)


def glitter_between(
    a: Sequence[Point], b: Sequence[Point], flecks: Flecks, colors: Sequence[str], line: Line, rng: random.Random
) -> list[InkPath]:
    """A coat of `colors[0]` with flecks of the other colours all over it."""
    band = band_between(a, b)
    if band is None:
        return []
    under = coat(band, colors[0], line, rng)
    if len(colors) < 2:
        return under
    return under + scattered_flecks(band, flecks, colors[1:], line, rng)


def scattered_flecks(
    band: Band, flecks: Flecks, colors: Sequence[str], line: Line, rng: random.Random
) -> list[InkPath]:
    gap = max(flecks.gap, MIN_GAP)
    xs = [x for x, _ in band.polygon]
    ys = [y for _, y in band.polygon]
    paths: list[InkPath] = []
    for row in range(math.floor(min(ys) / gap), math.ceil(max(ys) / gap) + 1):
        for column in range(math.floor(min(xs) / gap), math.ceil(max(xs) / gap) + 1):
            center = ((column + rng.uniform(-0.5, 0.5)) * gap, (row + rng.uniform(-0.5, 0.5)) * gap)
            if inside(band, center):
                size = flecks.size * rng.uniform(*FLECK_SIZE)
                paths += fleck(band, center, size, rng.choice(colors), line, rng)
    return paths


def fleck(band: Band, center: Point, size: float, color: str, line: Line, rng: random.Random) -> list[InkPath]:
    """One short stroke through `center`; nothing when it would leave the band."""
    angle = rng.uniform(0, math.pi)
    dx, dy = math.cos(angle) * size / 2, math.sin(angle) * size / 2
    ends = [(center[0] - dx, center[1] - dy), (center[0] + dx, center[1] + dy)]
    drawn = hand_path(landmarks_from_points(ends), line, rng, **FLECK_HAND)
    if not all(inside(band, point) for point in drawn):
        return []
    return ink_line(drawn, FLECK_NIB, FLECK_PRESSURE, color, rng, width=size * FLECK_WIDTH)
