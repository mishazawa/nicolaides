"""Lettering: always legible, even in blind styles (hard rule 3).

Two ways to letter, both with the single-stroke font in `glyphs.py`:

- `letter_marks`: separate strokes, one per glyph stroke (port of `Pen.letter` in
  prototypes/brushonly.py). The hand never drifts here. Each letter gets its own baseline
  jitter and slant. Used with `continuity.mode` = `free` and `one_line_per_subject`.
- `letter_route` / `letter_strokes`: one connected route through every glyph (or the same,
  cut into glyph strokes), for `continuity.mode = "one_line"` (port of `glyph_route` in
  prototypes/oneline.py). Every landmark is
  `SIGHTED`, so the hand sees the paper there and there is no blind drift on the letters;
  only the travel between letters shows.

Style keys (`[lettering]`): `height` (letter height in px, unless `size` is given), `width`
(ink width), `baseline_jitter` (px, ± per letter), `slant_jitter` (± shear per letter),
`letter_spacing` (× height between letters). `mode` has one value, `normal`.
The ink comes from the style's nib and pressure, with the lettering width and short
tapers `LETTER_TAPER` (brushonly).

Layout: `at` is the baseline point of the first line, its center (`align = "center"`) or
start (`"left"`). A `\\n` starts a new line `LINE_GAP` × height lower; each line is aligned
on its own.
"""

import random
from collections.abc import Sequence

from .base_types import InkPath, Landmark, Point
from .fills import row_spans
from .glyphs import Glyph, GlyphStroke, glyph_for
from .hand import SIGHTED, hand_path, landmarks_from_points
from .ink import ink_line
from .scene_types import Box
from .style_types import Lettering, Line, Nib, Pressure

LINE_GAP = 1.6  # baseline to baseline, × height (brushonly 38 px at 24, oneline2 43 at 27)
REFERENCE_HEIGHT = 24.0  # the letter height the hand constants below were tuned for

LETTER_HAND = dict(step=1.1, steer=0.35, max_turn=0.7, noise=0.02, landmark_error=0.7, overshoot=(0.0, 3.0))
LETTER_TAPER = (0.12, 0.2)
DOT_HAND = dict(step=0.8, steer=0.35, landmark_error=0.4, overshoot=(0.0, 1.0), blind=False)
DOT_WIDTH = 1.6  # × lettering.width
DOT_REACH = 2.0  # px the dab moves, at REFERENCE_HEIGHT

HEART_ROW = 0.8  # rows of the heart fill, × lettering.width apart
HEART_HAND = dict(step=1.0, steer=0.35, max_turn=0.7, noise=0.01, landmark_error=0.3, overshoot=(0.0, 0.5), blind=False)

ROUTE_DOT = ((0.0, -3.0), (3.0, 0.0), (0.0, 1.0), (-2.0, -2.0))  # oneline.py dot loop, px at 28
ROUTE_DOT_HEIGHT = 28.0
BOX_FILL = 0.8  # text in a box may take this fraction of the box width


def letter_marks(
    text: str,
    at: Point,
    lettering: Lettering,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
    *,
    size: float | None = None,
    align: str = "center",
) -> tuple[list[InkPath], int]:
    """Ink for `text`, as separate legible strokes, and how many strokes (pen lines) it took.

    Raises ValueError naming any character the font lacks.
    """
    height = lettering.height if size is None else size
    scale = height / REFERENCE_HEIGHT
    paths: list[InkPath] = []
    strokes = 0
    for char, left, baseline in layout(text, at, lettering, height, align):
        glyph = glyph_for(char)
        jittered = baseline + rng.uniform(-lettering.baseline_jitter, lettering.baseline_jitter)
        slant = rng.uniform(-lettering.slant_jitter, lettering.slant_jitter)
        for stroke in glyph.strokes:
            points = place(stroke.points, left, jittered, height, slant)
            paths += stroke_ink(stroke, points, lettering, nib, pressure, color, line, rng, scale)
            strokes += 1
        if glyph.filled:
            outline = [p for stroke in glyph.strokes for p in place(stroke.points, left, jittered, height, slant)]
            rows = heart_rows(outline, lettering.width)
            for row in rows:
                points = hand_path(landmarks_from_points(row, SIGHTED), line, rng, **HEART_HAND)
                paths += ink_line(points, nib, pressure, color, rng, width=lettering.width, end_taper=LETTER_TAPER, solid=True)
            strokes += len(rows)
    return paths, strokes


def letter_route(
    text: str,
    at: Point,
    lettering: Lettering,
    *,
    size: float | None = None,
    align: str = "center",
) -> list[Landmark]:
    """One connected route through every glyph of `text`, all landmarks `SIGHTED`.

    For `continuity.mode = "one_line"`: feed it to `hand_path` as part of the one line.
    Dots become a tiny loop, the heart its outline plus a zigzag through its inside.
    """
    strokes = letter_strokes(text, at, lettering, size=size, align=align)
    return [mark for stroke in strokes for mark in stroke]


def letter_strokes(
    text: str,
    at: Point,
    lettering: Lettering,
    *,
    size: float | None = None,
    align: str = "center",
) -> list[list[Landmark]]:
    """`letter_route` cut into its glyph strokes, in writing order (all landmarks `SIGHTED`).

    The one-line mode draws the travel between them with a light touch, so the letters
    stay legible although the pen never lifts.
    """
    height = lettering.height if size is None else size
    strokes: list[list[Landmark]] = []
    for char, left, baseline in layout(text, at, lettering, height, align):
        glyph = glyph_for(char)
        for stroke in glyph.strokes:
            points = place(stroke.points, left, baseline, height, 0.0)
            if stroke.kind == "dot":
                points = dot_loop(points[0], height)
            strokes.append(landmarks_from_points(points, SIGHTED))
        if glyph.filled:
            outline = [p for stroke in glyph.strokes for p in place(stroke.points, left, baseline, height, 0.0)]
            rows = []
            for k, (start, end) in enumerate(heart_rows(outline, lettering.width)):
                rows += [start, end] if k % 2 == 0 else [end, start]
            if rows:
                strokes.append(landmarks_from_points(rows, SIGHTED))
    return strokes


def text_in_box(text: str, box: Box, lettering: Lettering, size: float | None = None) -> tuple[Point, float]:
    """Where to put `text` so it is centered in `box`, and the letter height to use.

    Returns (anchor, height) for `letter_marks` / `letter_route` with `align = "center"`.
    The height is the style's (or `size`), shrunk if the widest line would take more than
    `BOX_FILL` of the box width.
    """
    x0, y0, x1, y1 = box
    height = lettering.height if size is None else size
    widest = max(line_width(line, lettering, height) for line in text.split("\n"))
    room = (x1 - x0) * BOX_FILL
    if widest > room > 0:
        height *= room / widest
    lines = text.count("\n") + 1
    block = height + (lines - 1) * height * LINE_GAP
    anchor = ((x0 + x1) / 2, (y0 + y1) / 2 - block / 2 + height)
    return anchor, height


def layout(text: str, at: Point, lettering: Lettering, height: float, align: str) -> list[tuple[str, float, float]]:
    """(character, left x, baseline y) for every character of `text`, spaces skipped."""
    placed = []
    for number, text_line in enumerate(text.split("\n")):
        baseline = at[1] + number * height * LINE_GAP
        width = line_width(text_line, lettering, height)
        left = at[0] - width / 2 if align == "center" else at[0]
        for char in text_line:
            glyph = glyph_for(char)
            if glyph.strokes:
                placed.append((char, left, baseline))
            left += (glyph.width + lettering.letter_spacing) * height
    return placed


def line_width(text_line: str, lettering: Lettering, height: float) -> float:
    """Width in px of one line of text: glyph widths plus letter spacing between them."""
    if not text_line:
        return 0.0
    glyphs: list[Glyph] = [glyph_for(char) for char in text_line]
    return sum(g.width for g in glyphs) * height + lettering.letter_spacing * height * (len(glyphs) - 1)


def place(points: Sequence[Point], left: float, baseline: float, height: float, slant: float) -> list[Point]:
    """Glyph coordinates (units of height, y down from the cap line) to canvas px.

    `slant` shears the letter: positive leans the top to the right (brushonly `sl`).
    """
    return [(left + (x + slant * (1 - y)) * height, baseline - height + y * height) for x, y in points]


def stroke_ink(
    stroke: GlyphStroke,
    points: list[Point],
    lettering: Lettering,
    nib: Nib,
    pressure: Pressure,
    color: str,
    line: Line,
    rng: random.Random,
    scale: float,
) -> list[InkPath]:
    """One glyph stroke through the hand. Dots are a short heavy dab."""
    if stroke.kind == "dot":
        x, y = points[0]
        reach = DOT_REACH * scale
        dab = landmarks_from_points([(x, y), (x + reach, y + reach)], SIGHTED)
        path = hand_path(dab, line, rng, **DOT_HAND)
        return ink_line(path, nib, pressure, color, rng, width=lettering.width * DOT_WIDTH, end_taper=LETTER_TAPER, solid=True)
    marks = landmarks_from_points(points if len(points) > 1 else points * 2)
    tweaks = dict(LETTER_HAND, landmark_error=LETTER_HAND["landmark_error"] * scale)
    path = hand_path(marks, line, rng, **tweaks, blind=False)
    return ink_line(path, nib, pressure, color, rng, width=lettering.width, end_taper=LETTER_TAPER, solid=True)


def heart_rows(outline: Sequence[Point], ink_width: float) -> list[tuple[Point, Point]]:
    """Horizontal spans inside a closed glyph outline, rows `HEART_ROW × ink_width` apart."""
    ys = [p[1] for p in outline]
    gap = max(0.5, ink_width * HEART_ROW)
    rows = []
    y = min(ys) + gap / 2
    while y < max(ys):
        for x0, x1 in row_spans(outline, y):
            if x1 - x0 > ink_width * 0.5:
                rows.append(((x0, y), (x1, y)))
        y += gap
    return rows


def dot_loop(at: Point, height: float) -> list[Point]:
    """The tiny loop that writes a dot inside a one-line route (oneline.py)."""
    scale = height / ROUTE_DOT_HEIGHT
    return [(at[0] + dx * scale, at[1] + dy * scale) for dx, dy in ROUTE_DOT]
