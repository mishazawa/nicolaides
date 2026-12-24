"""The torso of a figure, neck included, as one form.

Its width comes from the joints: shoulders placed `body.shoulders` heads apart are seen
from the front, shoulders at one place from the side, where the torso is `body.chest`
deep. Anything between is a torso turned that far, so no view needs its own shape.
"""

import math

from .base_types import Point
from .figure_forms import Form, FormLine
from .figure_skeleton import HIPS, Skeleton
from .plane import add, dot, length, mix, sub, turned, unit
from .scene_types import Body

CHEST_AT = 0.28  # share of the way from the shoulder line to the hip line
WAIST_AT = 0.62
CHEST_WIDTH = 0.8  # × the width at the shoulders, seen from the front
WAIST_WIDTH = 0.78  # × the mean of the widths at the shoulders and at the hips
WAIST_DEPTH = 0.83  # × body.chest
SHOULDER_TOP = (0.72, -0.06)  # × the half width at the shoulders, heads down the spine
SHOULDER_TIP = (1.0, 0.1)
SEAT = (0.75, 0.25)  # × the half width at the hips, heads below the hip line
CROTCH = 0.3  # heads below the hip line
LEGS = ("left_leg", "right_leg")


def torso_form(skeleton: Skeleton, head_px: float, body: Body) -> Form:
    """Neck, shoulders, sides and the seat. The two sides are drawn; the line under the
    seat only where no leg joins it (between two legs, behind a thigh in a side view)."""
    left_shoulder, right_shoulder = skeleton["L_sh"], skeleton["R_sh"]
    left_hip, right_hip = skeleton["L_hip"], skeleton["R_hip"]
    shoulders, hips = mix(left_shoulder, right_shoulder, 0.5), mix(left_hip, right_hip, 0.5)
    spine = unit(sub(hips, shoulders))
    across_shoulders, across_hips = across_lines(sub(left_shoulder, right_shoulder), sub(left_hip, right_hip), spine)
    unit_px = head_px
    depth = body.chest / 2 * unit_px

    turn_top = min(1.0, length(sub(left_shoulder, right_shoulder)) / (body.shoulders * unit_px))
    turn_seat = min(1.0, length(sub(left_hip, right_hip)) / (HIPS * unit_px))
    front_top = length(sub(left_shoulder, right_shoulder)) / 2 + body.arm / 2 * unit_px * turn_top
    front_seat = length(sub(left_hip, right_hip)) / 2 + body.leg / 2 * unit_px * turn_seat
    half_top = seen_width(front_top, depth, turn_top)
    half_chest = seen_width(front_top * CHEST_WIDTH, depth, turn_top)
    front_waist = (front_top + front_seat) / 2 * WAIST_WIDTH
    half_waist = seen_width(front_waist, depth * WAIST_DEPTH, (turn_top + turn_seat) / 2)
    half_seat = seen_width(front_seat, depth, turn_seat)

    neck = skeleton["neck"]
    neck_axis = unit(sub(skeleton["head"], neck), (-spine[0], -spine[1]))
    across_neck = turned(neck_axis)
    if dot(across_neck, across_shoulders) < 0:
        across_neck = (-across_neck[0], -across_neck[1])
    half_neck = body.neck / 2 * unit_px
    across_waist = unit(add(across_shoulders, across_hips), across_shoulders)

    def side(sign: float) -> list[Point]:
        """One side of the torso from the top of the neck down to the hip."""
        return [
            add(skeleton["head"], across_neck, sign * half_neck),
            add(neck, across_neck, sign * half_neck),
            add(add(shoulders, across_shoulders, sign * half_top * SHOULDER_TOP[0]), spine, SHOULDER_TOP[1] * unit_px),
            add(add(shoulders, across_shoulders, sign * half_top * SHOULDER_TIP[0]), spine, SHOULDER_TIP[1] * unit_px),
            add(mix(shoulders, hips, CHEST_AT), across_waist, sign * half_chest),
            add(mix(shoulders, hips, WAIST_AT), across_waist, sign * half_waist),
            add(hips, across_hips, sign * half_seat),
        ]

    def seat(sign: float) -> Point:
        return add(add(hips, across_hips, sign * half_seat * SEAT[0]), spine, SEAT[1] * unit_px)

    left, right = side(1.0), side(-1.0)
    under = [left[-1], seat(1.0), add(hips, spine, CROTCH * unit_px), seat(-1.0), right[-1]]
    outline = (*left, *under[1:-1], *reversed(right))
    lines = (
        FormLine("torso_right", tuple(right)),
        FormLine("seat", tuple(reversed(under)), under=LEGS),
        FormLine("torso_left", tuple(reversed(left))),
    )
    return Form("torso", outline, lines)


def across_lines(shoulder_line: Point, hip_line: Point, spine: Point) -> tuple[Point, Point]:
    """Unit vectors from the figure's right to its left at the shoulders and at the hips.
    Joints at one place (a side view) give no direction: the other pair's is used, and
    straight across the spine when neither has one."""
    fallback = turned(spine)
    top = unit(shoulder_line, (0.0, 0.0))
    seat = unit(hip_line, (0.0, 0.0))
    has_top, has_seat = length(shoulder_line) > 1.0, length(hip_line) > 1.0
    if not has_top and not has_seat:
        return fallback, fallback
    if not has_top:
        return seat, seat
    if not has_seat:
        return top, top
    return top, seat


def seen_width(front: float, depth: float, turn: float) -> float:
    """Half of what shows of a body that is `front` wide (already as the joints show it)
    and `depth` deep, turned so that `turn` (1 = from the front, 0 = from the side) of its
    width is left."""
    return math.hypot(front, depth * math.sqrt(max(0.0, 1.0 - turn * turn)))
