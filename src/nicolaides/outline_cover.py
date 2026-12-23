"""White-out of exactly what an outline encloses.

The plain white-out (`fills.whiteout`) paints each row from the leftmost to the rightmost
drawn point. That closes a form made of several open lines, but it also blanks the space
under an arch or between two legs. Here every outline is a closed form (its end joins its
start) and only its inside is painted, still with white hand strokes, row by row.
"""

import math
import random
from collections.abc import Sequence

from .base_types import InkPath, Point
from .fills import WHITEOUT_HAND, WHITEOUT_PRESSURE, row_spans
from .hand import hand_path, landmarks_from_points
from .ink import ink_line
from .style_types import Line, Nib, Occlusion

INSET = 1.5  # px a stroke stops short of the outline's line
MIN_ROW = 0.6  # px between rows in the thinnest forms
MIN_STROKE = 1.0  # px: shorter strokes are not drawn


def cover_outlines(
    outlines: Sequence[Sequence[Point]], occlusion: Occlusion, white: str, line: Line, rng: random.Random
) -> list[InkPath]:
    """White strokes over the inside of each outline. Nothing unless `occlusion.mode` is
    "whiteout"."""
    if occlusion.mode != "whiteout":
        return []
    return [path for outline in outlines for path in cover_outline(outline, occlusion, white, line, rng)]


def cover_outline(
    outline: Sequence[Point], occlusion: Occlusion, white: str, line: Line, rng: random.Random
) -> list[InkPath]:
    if len(outline) < 3:
        return []
    row = row_height(outline, occlusion.whiteout_row)
    inset = min(INSET, row)
    nib = Nib(kind="taper", base_width=2 * row, end_taper=(0.02, 0.02))
    bottom = max(y for _, y in outline)
    y = min(y for _, y in outline) + row
    paths: list[InkPath] = []
    while y < bottom:
        for x0, x1 in row_spans(outline, y):
            length = x1 - x0 - 2 * inset
            if length < MIN_STROKE:
                continue
            marks = landmarks_from_points([(x0 + inset, y), (x1 - inset, y)])
            tweaks = {**WHITEOUT_HAND, "step": min(WHITEOUT_HAND["step"], length / 3)}
            stroke = hand_path(marks, line, rng, **tweaks)
            paths += ink_line(stroke, nib, WHITEOUT_PRESSURE, white, rng)
        y += row
    return paths


def row_height(outline: Sequence[Point], widest: float) -> float:
    """Rows of `widest` px, finer in a thin form so its strokes don't spill over the edge.
    Half of area / perimeter is about a quarter of a thin form's thickness."""
    area = 0.0
    perimeter = 0.0
    for a, b in zip(outline, [*outline[1:], outline[0]]):
        area += (a[0] * b[1] - b[0] * a[1]) / 2
        perimeter += math.dist(a, b)
    if perimeter == 0:
        return widest
    return min(widest, max(MIN_ROW, abs(area) / perimeter / 2))
