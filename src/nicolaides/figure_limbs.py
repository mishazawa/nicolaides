"""Arms, legs and feet of a figure as forms.

A limb is a tube round its bones: widest just below its upper joint, narrower at each next
joint, with one landmark of each edge at the middle joint, which is what makes an elbow or
a knee readable. Widths are shares of `body.arm` / `body.leg`.
"""

from .base_types import Point
from .figure_forms import Form, FormLine, stations_between, tube_edges, tube_outline, without_start
from .figure_skeleton import SOLE, Skeleton, joint_name
from .plane import dot, frame_point, length, mix, sub, turned, unit
from .scene_types import Body

# Half widths as shares of the full width at the root (shoulder / hip).
ARM_SHARES = (0.0, 0.5, 1.0)  # of the upper arm: shoulder, middle, elbow
ARM_HALVES = (0.5, 0.48, 0.42)
FOREARM_SHARES = (0.3, 1.0)  # of the forearm: its thickest place, wrist
FOREARM_HALVES = (0.44, 0.33)
THIGH_SHARES = (0.0, 0.5, 1.0)
THIGH_HALVES = (0.5, 0.45, 0.33)
SHIN_SHARES = (0.3, 1.0)  # the calf, the ankle
SHIN_HALVES = (0.35, 0.25)
ARMPIT = 0.3  # heads: the arm's inner line starts this far below the shoulder

SIDE_VIEW_FOOT = 0.55  # heads from ankle to toe: a longer foot is seen from the side
ANKLE_HALF = 0.125  # heads
ALONG_SHIN = 0.75  # cosine: a foot that runs on along the shin points at the viewer, or away
LONGEST_FRONT_FOOT = 0.42  # heads from ankle to toe at most, drawn that way
MIN_HEEL = 0.1  # heads: the heel shows at least this far behind the ankle
# A foot seen from the side. Its front: (share of ankle -> toe, heads forward, heads towards
# the sole). Its heel: (× the heel's distance behind the ankle, heads towards the sole).
WEDGE_FRONT = ((0.0, 0.13, -0.02), (0.5, 0.0, 0.06), (1.0, 0.0, 0.1), (1.0, 0.03, 0.17), (1.0, -0.05, SOLE))
WEDGE_HEEL = ((1.0, SOLE), (1.2, 0.1), (0.65, -0.02))
# A foot seen from the front or the back: (share of ankle -> toe, heads on, heads across).
FRONT_FOOT_SHAPE = (
    (0.0, 0.0, -ANKLE_HALF), (0.5, 0.0, -0.17), (1.0, 0.0, -0.2), (1.0, 0.09, -0.1),
    (1.0, 0.09, 0.1), (1.0, 0.0, 0.2), (0.5, 0.0, 0.17), (0.0, 0.0, ANKLE_HALF),
)


def arm_form(side: str, skeleton: Skeleton, head_px: float, body: Body) -> Form:
    """Shoulder to wrist. The outer line runs down from the shoulder; the inner line starts
    at the armpit, so it does not run up into the chest."""
    shoulder, elbow, wrist = (skeleton[joint_name(side, joint)] for joint in ("sh", "el", "wr"))
    width = body.arm * head_px
    stations = [
        *stations_between(shoulder, elbow, ARM_SHARES, [h * width for h in ARM_HALVES]),
        *stations_between(elbow, wrist, FOREARM_SHARES, [h * width for h in FOREARM_HALVES]),
    ]
    first, second = tube_edges(stations)
    hips = mix(skeleton["L_hip"], skeleton["R_hip"], 0.5)
    outer, inner = farther_first(first, second, hips)
    outline = tube_outline(stations, first, second)
    cap = outline[-3:]  # round the shoulder: from the edge `second` starts at, over to `first`
    over_shoulder = [cap[1], cap[2]] if outer is first else [cap[1], cap[0]]
    lines = (
        FormLine(f"{side}_arm_outer", (*over_shoulder, *outer)),
        FormLine(f"{side}_arm_inner", tuple(reversed(without_start(inner, ARMPIT * head_px)))),
    )
    return Form(f"{side}_arm", outline, lines)


def leg_form(side: str, skeleton: Skeleton, head_px: float, body: Body) -> Form:
    hip, knee, ankle = (skeleton[joint_name(side, joint)] for joint in ("hip", "kn", "an"))
    width = body.leg * head_px
    stations = [
        *stations_between(hip, knee, THIGH_SHARES, [h * width for h in THIGH_HALVES]),
        *stations_between(knee, ankle, SHIN_SHARES, [h * width for h in SHIN_HALVES]),
    ]
    first, second = tube_edges(stations)
    other = "right" if side == "left" else "left"
    outer, inner = farther_first(first, second, skeleton[joint_name(other, "hip")])
    lines = (
        FormLine(f"{side}_leg_outer", tuple(outer)),
        FormLine(f"{side}_leg_inner", tuple(reversed(inner))),
    )
    return Form(f"{side}_leg", tube_outline(stations, first, second), lines)


def farther_first(first: list[Point], second: list[Point], centre: Point) -> tuple[list[Point], list[Point]]:
    """The two edges of a limb as (outer, inner): the outer one starts farther from `centre`."""
    if length(sub(first[0], centre)) >= length(sub(second[0], centre)):
        return first, second
    return second, first


def foot_form(side: str, skeleton: Skeleton, head_px: float) -> Form:
    """A foot from the heel to the toe joint, under the ankle. A long one is seen from the
    side and is a wedge with a flat sole and the heel behind the ankle; a short one points
    at the viewer and is short and wide."""
    knee, ankle, toe, heel = (skeleton[joint_name(side, joint)] for joint in ("kn", "an", "to", "he"))
    shin = unit(sub(ankle, knee))
    reach = length(sub(toe, ankle))
    towards_viewer = reach < SIDE_VIEW_FOOT * head_px or dot(unit(sub(toe, ankle), shin), shin) > ALONG_SHIN
    if towards_viewer:
        on = unit(sub(toe, ankle), shin)
        reach = min(reach, LONGEST_FRONT_FOOT * head_px)
        points = tuple(
            frame_point(ankle, on, turned(on), share * reach + ahead * head_px, aside * head_px)
            for share, ahead, aside in FRONT_FOOT_SHAPE
        )
        return Form(f"{side}_foot", points, (FormLine(f"{side}_foot", points),))
    on = unit(sub(toe, heel), shin)
    sole = turned(on)
    if dot(sole, shin) < 0:
        sole = (-sole[0], -sole[1])
    ahead = dot(sub(toe, ankle), on)
    behind = max(MIN_HEEL * head_px, dot(sub(ankle, heel), on))
    front = [frame_point(ankle, on, sole, share * ahead + more * head_px, down * head_px) for share, more, down in WEDGE_FRONT]
    back = [frame_point(ankle, on, sole, -times * behind, down * head_px) for times, down in WEDGE_HEEL]
    points = (*front, *back)
    return Form(f"{side}_foot", points, (FormLine(f"{side}_foot", points),))
