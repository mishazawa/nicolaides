"""Single-stroke hand-lettering font, as landmark data for the hand.

Glyph coordinates are in units of the letter height: x grows right from the glyph's left
edge (0 .. width), y grows down from the cap line (0) to the baseline (1).
Stroke kinds:
- "line":   straight segments between the points (the hand still wobbles through them)
- "smooth": a curve through the points (A–S curves in `prototypes/draw.py`, marked 's')
- "dot":    a short dab at the first point (period, dots of ! ? :)
A glyph with `filled = True` (♥) is an outline whose inside is filled with ink by scribbling.
Ported from `prototypes/draw.py` GLYPHS; the letters it lacked were added in the same hand.
"""

from dataclasses import dataclass

from .base_types import Point

HEART = "♥"


@dataclass(frozen=True)
class GlyphStroke:
    points: tuple[Point, ...]
    kind: str = "line"  # line | smooth | dot


@dataclass(frozen=True)
class Glyph:
    width: float  # advance width in letter heights (spacing comes from the style)
    strokes: tuple[GlyphStroke, ...]
    filled: bool = False


def line(*points: Point) -> GlyphStroke:
    return GlyphStroke(tuple(points), "line")


def smooth(*points: Point) -> GlyphStroke:
    return GlyphStroke(tuple(points), "smooth")


def dot(x: float, y: float) -> GlyphStroke:
    return GlyphStroke(((x, y), (x + 0.04, y + 0.05)), "dot")


O_RING = smooth(
    (0.4, 0), (0.12, 0.1), (0, 0.5), (0.12, 0.9), (0.4, 1),
    (0.68, 0.9), (0.8, 0.5), (0.68, 0.1), (0.4, 0), (0.3, 0.03),
)

GLYPHS: dict[str, Glyph] = {
    # from prototypes/draw.py
    "A": Glyph(0.8, (line((0, 1), (0.4, 0), (0.8, 1)), line((0.18, 0.6), (0.62, 0.6)))),
    "E": Glyph(0.62, (line((0.62, 0), (0, 0), (0, 1), (0.62, 1)), line((0, 0.5), (0.5, 0.5)))),
    "G": Glyph(0.8, (
        smooth((0.8, 0.18), (0.55, 0), (0.28, 0.02), (0.06, 0.25), (0, 0.52),
               (0.08, 0.8), (0.32, 1), (0.6, 0.98), (0.8, 0.82)),
        line((0.8, 0.82), (0.8, 0.56), (0.48, 0.56)),
    )),
    "H": Glyph(0.72, (line((0, 0), (0, 1)), line((0.72, 0), (0.72, 1)), line((0, 0.5), (0.72, 0.5)))),
    "I": Glyph(0.05, (line((0, 0), (0, 1)),)),
    "L": Glyph(0.58, (line((0, 0), (0, 1), (0.58, 1)),)),
    "R": Glyph(0.72, (
        line((0, 1), (0, 0)),
        smooth((0, 0), (0.45, 0), (0.68, 0.12), (0.68, 0.36), (0.45, 0.5), (0, 0.5)),
        line((0.36, 0.5), (0.74, 1)),
    )),
    "T": Glyph(0.8, (line((0, 0), (0.8, 0)), line((0.4, 0), (0.4, 1)))),
    "W": Glyph(1.05, (line((0, 0), (0.24, 1), (0.52, 0.32), (0.8, 1), (1.05, 0)),)),
    "S": Glyph(0.7, (
        smooth((0.68, 0.12), (0.45, 0), (0.15, 0.03), (0.03, 0.22), (0.15, 0.42),
               (0.5, 0.55), (0.7, 0.75), (0.58, 0.96), (0.25, 1), (0, 0.86)),
    )),
    "'": Glyph(0.05, (line((0, -0.02), (-0.04, 0.26)),)),
    ".": Glyph(0.08, (dot(0, 0.95),)),
    " ": Glyph(0.42, ()),
    # added in the same hand
    "B": Glyph(0.68, (
        line((0, 1), (0, 0)),
        smooth((0, 0), (0.42, 0), (0.6, 0.1), (0.6, 0.38), (0.4, 0.48), (0, 0.48)),
        smooth((0, 0.48), (0.48, 0.5), (0.68, 0.62), (0.68, 0.88), (0.45, 1), (0, 1)),
    )),
    "C": Glyph(0.74, (
        smooth((0.72, 0.18), (0.5, 0), (0.25, 0.03), (0.05, 0.25), (0, 0.52),
               (0.08, 0.8), (0.3, 1), (0.55, 0.98), (0.74, 0.82)),
    )),
    "D": Glyph(0.72, (
        line((0, 0), (0, 1)),
        smooth((0, 0), (0.35, 0), (0.62, 0.15), (0.72, 0.5), (0.62, 0.85), (0.35, 1), (0, 1)),
    )),
    "F": Glyph(0.6, (line((0.6, 0), (0, 0), (0, 1)), line((0, 0.5), (0.48, 0.5)))),
    "J": Glyph(0.5, (smooth((0.5, 0), (0.5, 0.75), (0.4, 0.96), (0.2, 1), (0, 0.85)),)),
    "K": Glyph(0.7, (line((0, 0), (0, 1)), line((0.66, 0), (0, 0.58)), line((0.2, 0.42), (0.7, 1)))),
    "M": Glyph(0.85, (line((0, 1), (0.05, 0), (0.42, 0.62), (0.8, 0), (0.85, 1)),)),
    "N": Glyph(0.7, (line((0, 1), (0, 0), (0.7, 1), (0.7, 0)),)),
    "O": Glyph(0.8, (O_RING,)),
    "P": Glyph(0.66, (
        line((0, 1), (0, 0)),
        smooth((0, 0), (0.42, 0), (0.64, 0.12), (0.64, 0.38), (0.42, 0.5), (0, 0.5)),
    )),
    "Q": Glyph(0.84, (O_RING, line((0.48, 0.72), (0.84, 1.04)))),
    "U": Glyph(0.72, (
        smooth((0, 0), (0, 0.7), (0.12, 0.94), (0.36, 1), (0.6, 0.94), (0.72, 0.7), (0.72, 0)),
    )),
    "V": Glyph(0.76, (line((0, 0), (0.38, 1), (0.76, 0)),)),
    "X": Glyph(0.7, (line((0, 0), (0.7, 1)), line((0.7, 0), (0, 1)))),
    "Y": Glyph(0.72, (line((0, 0), (0.36, 0.5), (0.72, 0)), line((0.36, 0.5), (0.36, 1)))),
    "Z": Glyph(0.7, (line((0, 0), (0.68, 0), (0, 1), (0.7, 1)),)),
    "0": Glyph(0.64, (
        smooth((0.32, 0), (0.06, 0.15), (0, 0.5), (0.06, 0.85), (0.32, 1),
               (0.58, 0.85), (0.64, 0.5), (0.58, 0.15), (0.32, 0), (0.24, 0.03)),
    )),
    "1": Glyph(0.3, (line((0, 0.2), (0.25, 0), (0.25, 1)),)),
    "2": Glyph(0.65, (
        smooth((0.02, 0.2), (0.2, 0.02), (0.45, 0), (0.62, 0.15), (0.6, 0.38), (0.3, 0.68), (0, 1)),
        line((0, 1), (0.65, 1)),
    )),
    "3": Glyph(0.64, (
        smooth((0.02, 0.12), (0.25, 0), (0.52, 0.04), (0.6, 0.22), (0.48, 0.42), (0.22, 0.48)),
        smooth((0.22, 0.48), (0.55, 0.56), (0.64, 0.78), (0.5, 0.96), (0.25, 1), (0, 0.88)),
    )),
    "4": Glyph(0.68, (line((0.5, 1), (0.5, 0), (0, 0.7), (0.68, 0.7)),)),
    "5": Glyph(0.64, (
        line((0.6, 0), (0.08, 0), (0.04, 0.45)),
        smooth((0.04, 0.45), (0.3, 0.38), (0.56, 0.48), (0.64, 0.72), (0.52, 0.94), (0.26, 1), (0, 0.9)),
    )),
    "6": Glyph(0.62, (
        smooth((0.56, 0.06), (0.32, 0), (0.1, 0.15), (0, 0.5), (0.06, 0.85), (0.3, 1),
               (0.54, 0.9), (0.62, 0.68), (0.5, 0.48), (0.28, 0.44), (0.06, 0.56)),
    )),
    "7": Glyph(0.64, (line((0, 0), (0.64, 0), (0.22, 1)),)),
    "8": Glyph(0.64, (
        smooth((0.32, 0.47), (0.08, 0.36), (0.06, 0.12), (0.32, 0), (0.56, 0.12), (0.54, 0.36),
               (0.32, 0.47), (0.04, 0.6), (0.02, 0.86), (0.32, 1), (0.62, 0.86), (0.6, 0.6),
               (0.32, 0.47)),
    )),
    "9": Glyph(0.62, (
        smooth((0.58, 0.44), (0.36, 0.56), (0.1, 0.5), (0, 0.28), (0.1, 0.06), (0.34, 0),
               (0.56, 0.1), (0.62, 0.4), (0.54, 0.8), (0.3, 1), (0.06, 0.92)),
    )),
    ",": Glyph(0.08, (line((0.04, 0.9), (0, 1.12)),)),
    "!": Glyph(0.08, (line((0.02, 0), (0, 0.7)), dot(0, 0.95))),
    "?": Glyph(0.58, (
        smooth((0, 0.18), (0.18, 0.02), (0.42, 0), (0.58, 0.16), (0.52, 0.36), (0.3, 0.5), (0.28, 0.7)),
        dot(0.28, 0.95),
    )),
    "-": Glyph(0.5, (line((0.05, 0.55), (0.45, 0.55)),)),
    ":": Glyph(0.08, (dot(0, 0.3), dot(0, 0.95))),
    # the heart from draw.py, as an outline route instead of a Bezier fill
    HEART: Glyph(0.75, (
        smooth((0.375, 0.397), (0.239, 0.254), (0.089, 0.267), (0.034, 0.428), (0.116, 0.589),
               (0.273, 0.688), (0.375, 0.8), (0.477, 0.688), (0.634, 0.589), (0.716, 0.428),
               (0.661, 0.267), (0.511, 0.254), (0.375, 0.397)),
    ), filled=True),
}


def normalize_char(char: str) -> str:
    """The font character for `char`: lowercase letters map to uppercase."""
    upper = char.upper()
    return upper if len(upper) == 1 else char


def supported_characters() -> str:
    """Every character the font can draw (lowercase letters also work, as uppercase)."""
    return "".join(sorted(GLYPHS))


def unsupported_characters(text: str) -> list[str]:
    """Characters of `text` the font can't draw, in order of first appearance.

    Newlines are allowed: they separate lines of a text block.
    """
    missing: list[str] = []
    for char in text:
        if char == "\n" or normalize_char(char) in GLYPHS or char in missing:
            continue
        missing.append(char)
    return missing


def glyph_for(char: str) -> Glyph:
    """The glyph for `char`, or ValueError naming the character."""
    glyph = GLYPHS.get(normalize_char(char))
    if glyph is None:
        raise ValueError(f"no glyph for {char!r} (U+{ord(char):04X}); supported: {supported_characters()}")
    return glyph
