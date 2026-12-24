"""Ink: lay a width profile along a hand path and emit it as filled polygons.

Width = nib × pressure × end taper. Ink is always emitted in chunks of ~70 points that
overlap their neighbours, because one polygon for a long self-crossing line leaves holes
where it crosses itself under the even-odd/nonzero rule (hard rule 5, `chisel` in oneline2).

Nib kinds (`nib.kind`):
- `taper` (brushonly `Pen.ink`): base width × pressure; long thin-ins and thin-outs, the
  `end_taper` fractions each randomized ×0.6–1.4 per line.
- `chisel` (oneline2 `chisel`): base width × (min_ratio .. max_ratio by the direction of travel
  against the nib `angle`) × pressure; `end_taper` as given.
- `round`: base width × pressure, no direction term; short rounded ends from `end_taper`.
- `dots`: like `round`, but the pen leaves separate touches: close together where the hand is
  slow, spread out where it is fast (`pen_dots.py`).
- `bristle`: the width of `taper`, laid down as `nib.bristles` thin lines side by side, each
  one a bristle that wanders and runs dry (`pen_bristles.py`). A line inked with
  `solid = True` (lettering) is written with the tip of the brush: one solid line.

`nib.fine_width` multiplies the width where the hand does fine work (landmark detail >= 0.6).

Pressure (`[pressure]`): each step, with chance `change_chance`, the hand picks a new target
pressure in `range` (oneline2). Pressure follows the target at rate `smoothing` and also
wobbles by gauss(0, smoothing × change_chance) per step, clamped to `range`. So
blind-contour (change_chance 0.012) gets long slow swells, and brush-manga (change_chance 1)
gets brushonly's per-step gaussian random walk (sd 0.04, clamped to 0.65–1.25).
"""

import math
import random
from collections.abc import Sequence

from .base_types import InkPath, Point
from .hand import FINE_DETAIL
from .pen_bristles import bristle_lines, bristles_for
from .pen_dots import dot_marks
from .style_types import Nib, Pressure

CHUNK = 70  # points per polygon
CHUNK_OVERLAP = 2  # points shared with each neighbouring chunk
TAPER_RANDOM = (0.6, 1.4)  # taper nib: end_taper fractions randomized by this factor
TAPER_FLOOR = {"taper": 0.08, "chisel": 0.12, "round": 0.35, "dots": 0.35, "bristle": 0.3}  # thinnest end, × width
TAPER_POWER = {"taper": 0.6, "chisel": 0.6, "round": 0.5, "dots": 0.5, "bristle": 0.6}
FINE_RAMP = 5  # points before and after over which the pen lightens for fine work
CHISEL_SPAN = 2  # chisel direction is measured over i-2 .. i+2


def ink_line(
    points: Sequence[Point],
    nib: Nib,
    pressure: Pressure,
    color: str,
    rng: random.Random,
    *,
    width: float | None = None,
    opacity: float = 1.0,
    end_taper: tuple[float, float] | None = None,
    details: Sequence[float] | None = None,
    solid: bool = False,
) -> list[InkPath]:
    """Ink along a hand path, as overlapping polygon chunks.

    `width` overrides `nib.base_width` and `end_taper` overrides `nib.end_taper` for one line
    (fills, lettering, background). `details` (one per point, from the hand) makes fine work
    `nib.fine_width` times as wide. `solid` keeps the bristle nib from splitting the line
    into bristles (letters must stay legible). Fewer than 2 points make no ink.
    """
    if len(points) < 2:
        return []
    shape, pressures = width_profile(points, nib, pressure, rng, width=width, end_taper=end_taper)
    half_widths = [w * p for w, p in zip(shape, pressures)]
    if details is not None:
        half_widths = [w * f for w, f in zip(half_widths, fine_factors(details, nib))]
    if nib.kind == "bristle" and not solid:
        count = bristles_for(nib, width)
        return bristle_polygons(points, half_widths, relative(pressures, pressure), count, nib, color, opacity, rng)
    return line_polygons(points, half_widths, nib, color, opacity, rng)


def line_polygons(
    points: Sequence[Point], half_widths: Sequence[float], nib: Nib, color: str, opacity: float, rng: random.Random
) -> list[InkPath]:
    """The ink of one line: separate touches for the `dots` nib, a solid line for the others."""
    if nib.kind == "dots":
        return dot_marks(points, half_widths, nib, color, opacity, rng)
    return chunked_polygons(points, half_widths, color, opacity)


def bristle_polygons(
    points: Sequence[Point], half_widths: Sequence[float], pressures: Sequence[float], count: int, nib: Nib,
    color: str, opacity: float, rng: random.Random,
) -> list[InkPath]:
    """The ink of one line of the `bristle` nib: every unbroken run of every bristle is
    inked as a thin line of its own. `pressures` are relative (0..1)."""
    paths: list[InkPath] = []
    for run, widths in bristle_lines(points, half_widths, pressures, count, nib, rng):
        paths += chunked_polygons(run, widths, color, opacity)
    return paths


def relative(pressures: Sequence[float], pressure: Pressure) -> list[float]:
    """Pressures as 0 (the lightest of `pressure.range`) .. 1 (the heaviest)."""
    low, high = pressure.range
    if high <= low:
        return [0.5] * len(pressures)
    return [min(1.0, max(0.0, (p - low) / (high - low))) for p in pressures]


def ink_segments(
    segments: Sequence[Sequence[Point]],
    nib: Nib,
    pressure: Pressure,
    color: str,
    rng: random.Random,
    *,
    width: float | None = None,
    weights: Sequence[float] | None = None,
    steady: Sequence[bool] | None = None,
    details: Sequence[Sequence[float]] | None = None,
) -> list[list[InkPath]]:
    """Ink for one continuous line that was drawn in pieces (`hand.hand_segments`).

    Pressure and end tapers run over the whole line, as if it were one `ink_line`; the
    polygons are chunked per piece so each piece's ink can go to its own subject. A piece
    starts at the previous piece's last point, which is counted once. `weights` (one per
    piece, default 1) multiply the width of each piece: the hand presses less on some parts
    of the line (a light travel between letters) without lifting the pen. A `steady` piece
    ignores the pressure swells (letters are written with an even touch). `details` (per
    piece, one per point) works as in `ink_line`; a steady piece keeps its width, and the
    bristle nib writes it as one solid line.
    """
    points: list[Point] = []
    spans: list[tuple[int, int]] = []
    factors: list[float] = []
    for k, segment in enumerate(segments):
        start = len(points)
        skip = 1 if points and segment and segment[0] == points[-1] else 0
        points += segment[skip:]
        factors += (fine_factors(details[k], nib) if details is not None else [1.0] * len(segment))[skip:]
        spans.append((max(0, start - skip), len(points)))
    if len(points) < 2:
        return [[] for _ in segments]
    shape, pressures = width_profile(points, nib, pressure, rng, width=width)
    result = []
    for k, (start, end) in enumerate(spans):
        if end - start < 2:
            result.append([])
            continue
        weight = 1.0 if weights is None else weights[k]
        even = steady is not None and steady[k]
        widths = [shape[i] * weight * (1.0 if even else pressures[i] * factors[i]) for i in range(start, end)]
        if nib.kind == "bristle" and not even:
            count = bristles_for(nib, (nib.base_width if width is None else width) * weight)
            press = relative(pressures[start:end], pressure)
            result.append(bristle_polygons(points[start:end], widths, press, count, nib, color, 1.0, rng))
        else:
            result.append(line_polygons(points[start:end], widths, nib, color, 1.0, rng))
    return result


def fine_factors(details: Sequence[float], nib: Nib) -> list[float]:
    """Width multiplier at every point: `nib.fine_width` on fine work, 1 elsewhere, eased
    over a few points so the line thins instead of stepping."""
    if nib.fine_width == 1.0:
        return [1.0] * len(details)
    targets = [nib.fine_width if detail >= FINE_DETAIL else 1.0 for detail in details]
    factors = []
    for i in range(len(targets)):
        window = targets[max(0, i - FINE_RAMP): i + FINE_RAMP + 1]
        factors.append(sum(window) / len(window))
    return factors


def width_profile(
    points: Sequence[Point],
    nib: Nib,
    pressure: Pressure,
    rng: random.Random,
    *,
    width: float | None = None,
    end_taper: tuple[float, float] | None = None,
) -> tuple[list[float], list[float]]:
    """(half width from nib and end taper, pressure) at every point."""
    base = nib.base_width if width is None else width
    taper_in, taper_out = nib.end_taper if end_taper is None else end_taper
    if nib.kind == "taper":
        taper_in *= rng.uniform(*TAPER_RANDOM)
        taper_out *= rng.uniform(*TAPER_RANDOM)
    pressures = pressure_profile(len(points), pressure, rng)
    shape = []
    for i in range(len(points)):
        taper = end_taper_factor(i, len(points), taper_in, taper_out, nib.kind)
        shape.append(base * nib_factor(points, i, nib) * taper / 2)
    return shape, pressures


def pressure_profile(count: int, pressure: Pressure, rng: random.Random) -> list[float]:
    """Pressure at each of `count` steps (see the module docstring)."""
    low, high = pressure.range
    current = min(high, max(low, 1.0))
    target = current
    wobble = pressure.smoothing * pressure.change_chance
    values = []
    for _ in range(count):
        if rng.random() < pressure.change_chance:
            target = rng.uniform(low, high)
        current += (target - current) * pressure.smoothing + rng.gauss(0, wobble)
        current = min(high, max(low, current))
        values.append(current)
    return values


def nib_factor(points: Sequence[Point], i: int, nib: Nib) -> float:
    """Width multiplier from the nib shape at point i (1 for taper and round nibs)."""
    if nib.kind != "chisel":
        return 1.0
    n = len(points)
    a = points[max(0, i - CHISEL_SPAN)]
    b = points[min(n - 1, i + CHISEL_SPAN)]
    direction = math.atan2(b[1] - a[1], b[0] - a[0])
    across = abs(math.sin(direction - math.radians(nib.angle)))
    return nib.min_ratio + (nib.max_ratio - nib.min_ratio) * across


def end_taper_factor(i: int, count: int, taper_in: float, taper_out: float, kind: str) -> float:
    """Width multiplier for thinning in at the start and out at the end of a line."""
    t = i / (count - 1)
    ramp_in = t / taper_in if taper_in > 0 else 1.0
    ramp_out = (1 - t) / taper_out if taper_out > 0 else 1.0
    ramp = min(1.0, ramp_in, ramp_out)
    return max(TAPER_FLOOR[kind], ramp) ** TAPER_POWER[kind]


def chunked_polygons(
    points: Sequence[Point], half_widths: Sequence[float], color: str, opacity: float
) -> list[InkPath]:
    """Outline polygons of ~CHUNK points each, overlapping so joins and crossings stay solid."""
    n = len(points)
    paths = []
    for start in range(0, n - 1, CHUNK):
        left: list[Point] = []
        right: list[Point] = []
        for i in range(max(0, start - CHUNK_OVERLAP), min(n, start + CHUNK + CHUNK_OVERLAP)):
            nx, ny = unit_normal(points, i)
            px, py = points[i]
            w = half_widths[i]
            left.append((px + nx * w, py + ny * w))
            right.append((px - nx * w, py - ny * w))
        paths.append(InkPath(tuple(left + right[::-1]), color, opacity))
    return paths


def unit_normal(points: Sequence[Point], i: int) -> Point:
    """The unit normal of the path at point i (from its neighbours)."""
    a = points[max(0, i - 1)]
    b = points[min(len(points) - 1, i + 1)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1.0
    return (-dy / length, dx / length)
