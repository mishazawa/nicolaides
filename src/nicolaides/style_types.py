"""The style as plain frozen dataclasses: one per TOML section.

These dataclasses ARE the style schema. `style.py` walks their fields to validate a TOML
file: the field name is the key, the type hint is the expected type, the default is used
when the key is missing, and `metadata["choices"]` lists allowed values of an enum key.
Defaults are chosen so that a key missing from a built-in style means what its prototype did.
"""

from dataclasses import dataclass, field
from typing import Any

SCENE_KINDS = ("frame", "tone", "bubble", "text", "drawing", "shadow")


def choice(default: Any, *values: str) -> Any:
    """A field whose value (or each list item) must be one of `values`."""
    return field(default=default, metadata={"choices": values})


@dataclass(frozen=True)
class Meta:
    id: str = ""
    name: str = ""
    version: int = 1
    engine: str = choice("hand", "hand")


@dataclass(frozen=True)
class Prompt:
    description: str = ""
    do: tuple[str, ...] = ()
    dont: tuple[str, ...] = ()


@dataclass(frozen=True)
class Blind:
    """[line.blind]: drift that builds up because the eye never checks the paper."""

    drift: float = 0.0  # px of new drift per landmark; 0 = sighted drawing
    memory: float = 0.0  # how long drift persists (0.8 forgets fast, 0.99 wanders)
    detail_factor: float = 1.0  # drift multiplier on detail >= 0.6 points
    detail_step_factor: float = 1.0  # step multiplier on detail >= 0.6 points


@dataclass(frozen=True)
class Line:
    step: float = 2.4  # px per pen step
    steer: float = 0.14  # how hard the pen turns toward the next landmark
    curvature_noise: float = 0.035  # random wandering of curvature
    landmark_error: float = 3.0  # px of random miss per landmark
    overshoot: tuple[float, float] = (0.0, 10.0)  # px past an end (min, max)
    max_turn: float = 0.9  # rad per step (oneline2.hand clamps at 0.9)
    blind: Blind = field(default_factory=Blind)


@dataclass(frozen=True)
class Nib:
    kind: str = choice("taper", "chisel", "dots", "round", "taper", "bristle")
    base_width: float = 3.4
    fine_width: float = 1.0  # x base_width on detail >= 0.6 points (eyes, mouth)
    angle: float = 38.0  # chisel only: degrees; thick across it, thin along it
    min_ratio: float = 0.22  # chisel only: thinnest part relative to base
    max_ratio: float = 1.55  # chisel only: thickest part relative to base
    end_taper: tuple[float, float] = (0.18, 0.30)  # fraction of the line to thin in / out
    dot_gap: tuple[float, float] = (0.8, 4.5)  # dots only: px between touches when slow / at full speed
    dot_speedup: float = 26.0  # dots only: px from a stop (end, corner) until the hand is at full speed
    dot_hesitation: float = 120.0  # dots only: a random slow-down about every this many px; 0 = none
    bristles: int = 9  # bristle only: thin lines side by side in a line of base_width (fewer in a thinner line)
    bristle_spread: float = 0.3  # bristle only: at full pressure the bristles fan out this much wider than the line
    bristle_dryness: float = 0.4  # bristle only: 0 = no bristle ever breaks off, 1 = more gaps than ink
    bristle_variation: float = 0.35  # bristle only: how unequal the bristles are in width and in how soon they dry
    # bristle only: px of line one dip of ink lasts before bristles run out; 0 = never. A stroke is one
    # dip, so keep it 0 in the one-line modes, where a whole subject or picture is one stroke
    bristle_load: float = 0.0


@dataclass(frozen=True)
class Pressure:
    range: tuple[float, float] = (0.65, 1.25)
    change_chance: float = 1.0  # chance per step to start pressing differently
    smoothing: float = 0.04  # how fast pressure follows (lower = longer swells)


@dataclass(frozen=True)
class Continuity:
    mode: str = choice("free", "one_line", "one_line_per_subject", "free")
    # Draw (and overlap) order by scene kind; None = plain file order.
    subjects_order: tuple[str, ...] | None = choice(None, *SCENE_KINDS)


@dataclass(frozen=True)
class Lettering:
    mode: str = choice("normal", "normal")
    height: float = 24.0
    width: float = 2.6
    baseline_jitter: float = 1.8
    slant_jitter: float = 0.06
    letter_spacing: float = 0.34  # x height


@dataclass(frozen=True)
class Proportions:
    head_scale: float = 1.0
    head_tilt: float = 0.0  # degrees
    head_lift: float = 0.0  # px the head floats up from the body
    body_scale: tuple[float, float] = (1.0, 1.0)  # x, y
    limb_length: float = 1.0
    warp: float = 0.0  # px: how far a smooth bend of the whole drawing moves its landmarks
    warp_size: float = 300.0  # px across one bulge of the bend (smaller = more local)


@dataclass(frozen=True)
class Fills:
    shadow: str = choice("scribble", "zigzag", "scribble", "none")
    solid_black: str = choice("scribble", "scribble", "none")
    scribble_spacing: float = 2.6
    scribble_width: float = 6.0
    shine_strokes: int = 0  # white strokes laid over solid blacks
    # region fills (drawing fills of kind "hatching" / "screentone"); a fill's own keys win
    hatching: str = choice("lines", "lines", "none")
    hatching_gap: float = 5.0  # px between strokes
    hatching_angle: float = 45.0  # degrees, counter-clockwise on the page (45 = "/")
    hatching_width: float = 1.7  # ink width of a stroke
    screentone: str = choice("dots", "dots", "none")
    screentone_gap: float = 6.0  # px between dots
    screentone_dot: float = 3.2  # px across a dot
    screentone_angle: float = 45.0  # grid rotation, degrees
    flat: str = choice("strokes", "strokes", "none")  # an even coat of one ink, no gaps
    glitter: str = choice("flecks", "flecks", "none")  # a coat covered in flecks, colours from palette.glitter
    glitter_gap: float = 3.0  # px between flecks
    glitter_fleck: float = 2.4  # px across a fleck


@dataclass(frozen=True)
class Weights:
    """[weights]: ink width of the engine's own outlines, x nib.base_width."""

    frame: float | None = None  # None = 0.9 for a frame drawn in one lap, 1.05 for four sides
    bubble: float = 0.85
    tone_outline: float = 0.5  # the cut edge of a tone zone, when it is inked


@dataclass(frozen=True)
class Occlusion:
    mode: str = choice("none", "whiteout", "none")
    whiteout_row: float = 3.5
    skip_hidden_lines: bool = True


@dataclass(frozen=True)
class Background:
    kind: str = choice("none", "wind_lines", "hatching", "screentone", "none")
    line_width: tuple[float, float] = (0.9, 1.7)
    row_gap: tuple[float, float] = (9.0, 16.0)
    opacity: tuple[float, float] = (0.55, 0.9)
    box: tuple[float, float, float, float] | None = None  # x0, y0, x1, y1; None = the whole frame


@dataclass(frozen=True)
class Palette:
    paper: str = "#fbfaf6"
    ink: str = "#141414"
    white: str | None = None  # colour of white-out, shine and white routes; None = the paper
    spot: str | None = None  # the one extra ink besides black (`ink = "spot"`); None = the style has none
    glitter: tuple[str, ...] = ("#a3a3a8", "#7d7d83", "#c9c9cd", "#f4f4f4")  # the coat, then its flecks


def white_color(palette: Palette) -> str:
    """The colour of white-out, shine strokes and white routes: `palette.white`, else the paper."""
    return palette.paper if palette.white is None else palette.white


def route_color(ink: str, palette: Palette) -> str:
    """The colour of a route's `ink`. A spot line in a style without a spot colour is black:
    the line itself must not disappear."""
    if ink == "white":
        return white_color(palette)
    if ink == "spot" and palette.spot is not None:
        return palette.spot
    return palette.ink


@dataclass(frozen=True)
class Texture:
    ink_edge_roughness: float = 1.8
    ink_breakup: float = 0.05
    paper_grain: float = 0.35


@dataclass(frozen=True)
class Output:
    size: tuple[int, int] = (700, 990)
    scale: float = 2.0
    formats: tuple[str, ...] = choice(("png", "svg"), "png", "svg")


@dataclass(frozen=True)
class Style:
    meta: Meta = field(default_factory=Meta)
    prompt: Prompt = field(default_factory=Prompt)
    line: Line = field(default_factory=Line)
    nib: Nib = field(default_factory=Nib)
    pressure: Pressure = field(default_factory=Pressure)
    continuity: Continuity = field(default_factory=Continuity)
    lettering: Lettering = field(default_factory=Lettering)
    proportions: Proportions = field(default_factory=Proportions)
    fills: Fills = field(default_factory=Fills)
    weights: Weights = field(default_factory=Weights)
    occlusion: Occlusion = field(default_factory=Occlusion)
    background: Background = field(default_factory=Background)
    palette: Palette = field(default_factory=Palette)
    texture: Texture = field(default_factory=Texture)
    output: Output = field(default_factory=Output)
