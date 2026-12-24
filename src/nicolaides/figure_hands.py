"""A figure's hands as forms, at three levels of detail.

The number of fingers is fixed here, so it cannot come out wrong: a mitten (the back of
the hand and the four fingers as one shape) with a thumb beside it; the same with three
short lines that part four fingers; or four separate fingers and a thumb. Which level is
drawn depends on how big the hand is against what the style's pen can draw (`hand_level`).

Shapes are an open hand in its own frame, in heads: `a` from the wrist towards the
fingertips, `b` across the hand towards the thumb. `curl` shortens what is beyond the
knuckles and pulls the thumb in, up to a fist.
"""

from .base_types import Point
from .figure_forms import Form, FormLine
from .figure_skeleton import HAND, PALM, Skeleton, joint_name
from .plane import frame_point, length, sub, turned, unit
from .scene_types import Hand

LEVELS = ("mitten", "lines", "fingers")
FINGERS = 4
LINES_FROM = 5.0  # the palm is this many narrowest fingertips of the style across: finger lines
FINGERS_FROM = 12.0  # ... and separate fingers
HAND_DETAIL = 1.0  # hand landmarks are close together: fine work
SHORTEST = 0.4  # a hand that points at the viewer is drawn at least this share of its length
KNUCKLES = 0.36  # a: what is beyond this curls
CURLED = 0.55  # a fist's fingers lose this share of their length
THUMB_IN = 0.45  # a fist's thumb comes this share of the way in across the palm

Shape = tuple[tuple[float, float], ...]

MITTEN: Shape = (
    (0.0, -0.10), (0.22, -0.19), (0.48, -0.20), (0.68, -0.15), (0.75, -0.02),
    (0.68, 0.11), (0.48, 0.17), (0.30, 0.18), (0.0, 0.10),
)
THUMB: Shape = ((0.12, 0.15), (0.27, 0.31), (0.41, 0.37), (0.47, 0.28), (0.34, 0.19))
THUMB_ROOT = (0.20, 0.10)  # closes the thumb's outline inside the palm
FINGER_LINES: tuple[Shape, ...] = (
    ((0.47, -0.105), (0.66, -0.11)),
    ((0.48, -0.02), (0.72, -0.02)),
    ((0.47, 0.07), (0.68, 0.075)),
)
# Separate fingers, from the little finger to the index: (b of its two sides, a of its tip).
FINGER_SIDES = ((-0.20, -0.12, 0.60), (-0.12, -0.025, 0.71), (-0.025, 0.075, 0.75), (0.075, 0.17, 0.70))
FINGER_ROOTS = (0.36, 0.38, 0.40, 0.40, 0.38)  # a of the five places where finger sides start
TIP_ROUND = 0.035  # the corners of a fingertip are cut by this
PALM_OUT: Shape = ((0.0, -0.10), (0.2, -0.19), (FINGER_ROOTS[0], -0.20))
PALM_IN: Shape = ((FINGER_ROOTS[4], 0.17), (0.30, 0.18), (0.0, 0.10))


def hand_level(detail: str, head_px: float, fingertip: float) -> str:
    """The level a hand is drawn at. `detail` other than "auto" is the scene's own choice.
    `fingertip` is the narrowest fingertip the style draws (lint.narrowest_turn)."""
    if detail != "auto":
        return detail
    palm = PALM * head_px
    if palm >= FINGERS_FROM * fingertip:
        return "fingers"
    if palm >= LINES_FROM * fingertip:
        return "lines"
    return "mitten"


def thumb_side(side: str, shows: str, along: Point) -> Point:
    """The unit vector across the hand towards the thumb. Seen palm up, a right hand with
    its fingers pointing up the page has its thumb on the viewer's right; the left hand and
    the back of either hand are its mirror images."""
    across = turned(along)  # fingers up the page -> the viewer's left
    mirrored = (side == "left") != (shows == "back")
    return across if mirrored else (-across[0], -across[1])


def curled(shape: Shape, curl: float) -> Shape:
    """`shape` with what lies beyond the knuckles pulled back by `curl`."""
    keep = 1.0 - CURLED * curl * curl  # a relaxed hand is nearly as long as an open one
    return tuple((a if a <= KNUCKLES else KNUCKLES + (a - KNUCKLES) * keep, b) for a, b in shape)


def curled_thumb(shape: Shape, curl: float) -> Shape:
    """The thumb brought in across the palm by `curl`."""
    root = THUMB[0][1]
    return tuple((a, b if b <= root else root + (b - root) * (1.0 - THUMB_IN * curl * curl)) for a, b in shape)


def hand_forms(side: str, skeleton: Skeleton, head_px: float, hand: Hand, shows: str, level: str) -> list[Form]:
    """The hand as forms, back to front: the palm with its fingers, then the thumb."""
    wrist, tip = skeleton[joint_name(side, "wr")], skeleton[joint_name(side, "tip")]
    forearm = unit(sub(wrist, skeleton[joint_name(side, "el")]))
    along = unit(sub(tip, wrist), forearm)
    across = thumb_side(side, shows, along)
    stretch = max(SHORTEST, min(1.1, length(sub(tip, wrist)) / (HAND * head_px)))

    def placed(shape: Shape) -> tuple[Point, ...]:
        return tuple(frame_point(wrist, along, across, a * stretch * head_px, b * head_px) for a, b in shape)

    def line(name: str, shape: Shape, smooth: bool = True) -> FormLine:
        return FormLine(f"{side}_{name}", placed(shape), smooth=smooth, detail=HAND_DETAIL)

    thumb_shape = curled_thumb(THUMB, hand.curl)
    thumb = Form(f"{side}_thumb", placed((*thumb_shape, THUMB_ROOT)), (line("thumb", thumb_shape),))
    if level == "fingers":
        shapes = [curled(shape, hand.curl) for shape in finger_shapes()]
        lines = [line("palm_outer", PALM_OUT)]
        lines += [line(f"finger_{FINGERS - k}", shape) for k, shape in enumerate(shapes)]
        lines.append(line("palm_inner", PALM_IN))
        outline = (*PALM_OUT, *(point for shape in shapes for point in shape), *PALM_IN)
        return [Form(f"{side}_hand", placed(outline), tuple(lines)), thumb]
    mitten = curled(MITTEN, hand.curl)
    lines = [line("hand", mitten)]
    if level == "lines":
        lines += [
            line(f"finger_line_{k + 1}", curled(shape, hand.curl), smooth=False) for k, shape in enumerate(FINGER_LINES)
        ]
    return [Form(f"{side}_hand", placed(mitten), tuple(lines)), thumb]


def finger_shapes() -> list[Shape]:
    """The four fingers, little finger first: each from its root up one side, round the
    tip and down the other side to the next root."""
    shapes = []
    for k, (b0, b1, tip) in enumerate(FINGER_SIDES):
        middle = (b0 + b1) / 2
        shapes.append((
            (FINGER_ROOTS[k], b0),
            (tip - TIP_ROUND, b0 + 0.008),
            (tip, middle),
            (tip - TIP_ROUND, b1 - 0.008),
            (FINGER_ROOTS[k + 1], b1),
        ))
    return shapes
