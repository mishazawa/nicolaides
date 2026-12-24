"""A `figure` subject turned into an ordinary drawing.

The scene gives a skeleton; here it becomes forms (head, torso, two arms with hands, two
legs with feet: figure_head.py, figure_torso.py, figure_limbs.py, figure_hands.py), the
forms are put in depth order, the stretches of their lines that a nearer form hides are
cut out (hidden_lines.py), and what is left becomes the routes of a `Drawing`. Nothing is
drawn here: the hand draws those routes like any others, so a crooked figure is the
style's doing, and a figure with a wrong number of limbs or fingers cannot happen.

The style is needed for two things only: how fine a hand its pen can draw, and whether it
whites out (then every form's outline is added as an undrawn `cover` route).

The routes are listed as one walk round the body (head, the figure's right arm, right
side, right leg, across the seat, left leg, left side, left arm), so a one-line style
needs no long travel.
"""

import dataclasses
import math
import re
from collections.abc import Sequence

from .base_types import Landmark, Point
from .errors import SceneError
from .figure_forms import Form, FormLine
from .figure_hands import LEVELS, hand_forms, hand_level
from .figure_head import head_forms
from .figure_limbs import arm_form, foot_form, leg_form
from .figure_skeleton import (
    PALM,
    SIDES,
    THIGH,
    Skeleton,
    bone_warnings,
    from_behind,
    full_skeleton,
    in_profile,
    joint_name,
    near_side,
    other_side,
    seen_from,
)
from .figure_torso import torso_form
from .hidden_lines import piece_length, visible_pieces
from .pen_limits import narrowest_turn, smallest_shape
from .plane import dot, length, mix, sub, unit
from .scene_types import Drawing, Figure, Fill, Hand, Route, Scene, Subject
from .smooth_curve import smooth_landmarks
from .style_types import Style

PARTS = ("head", "torso", "left_arm", "right_arm", "left_leg", "right_leg")
SPECK = 0.08  # heads: a visible stretch of a line shorter than this is not drawn
RAISED_THIGH = math.radians(50)  # a thigh this far off the spine's direction lies over the torso
SHORT_THIGH = 0.6  # ... and so does one that looks this short (it points at the viewer)
ARM_OVER = 0.1  # heads: an arm is ranked this much nearer than its elbow and wrist are
HEAD_OVER = 0.3  # heads: and the head this much nearer than the nose
SMALL_HEAD = 2.0  # warnings: a head under this many smallest shapes of the style
COVER_SUFFIX = "_cover"

# Every id a body route can have, before the "_2", "_3" of a line cut into pieces.
BODY_ROUTE_IDS = (
    "head", "skull", "profile", "jaw", "eye", "eye_far", "eye_near", "nose", "mouth", "hair",
    "torso_left", "torso_right", "seat", "torso", "left_thumb", "right_thumb",
    *(
        f"{side}_{name}"
        for side in SIDES
        for name in (
            "arm", "arm_outer", "arm_inner", "hand", "palm_outer", "palm_inner", "leg", "leg_outer", "leg_inner", "foot",
            *(f"finger_{k}" for k in range(1, 5)), *(f"finger_line_{k}" for k in range(1, 4)),
        )
    ),
)


def with_figures(scene: Scene, style: Style) -> Scene:
    """The scene with every figure replaced by the drawing it becomes in `style`."""
    subjects = tuple(figure_drawing(s, style) if isinstance(s, Figure) else s for s in scene.subjects)
    return dataclasses.replace(scene, subjects=subjects)


def figure_drawing(figure: Figure, style: Style) -> Drawing:
    """The figure as a drawing: body routes in walk order, then the scene's own routes."""
    unit_px = figure.head_px
    skeleton = full_skeleton(figure.joints, unit_px)
    facing = seen_from(figure.joints, unit_px)
    level = hand_level(figure.hand_detail, unit_px, narrowest_turn(style))
    parts = body_parts(figure, skeleton, facing, level)
    order = part_order(figure, skeleton, facing)
    forms = [form for part in order for form in parts[part]]
    own_covers = [route_outline(route) for route in figure.routes if route.id in figure.cover]

    routes: dict[str, list[Route]] = {}
    for depth, form in enumerate(forms):
        nearer = [other.outline for other in forms[depth + 1:]] + own_covers
        for line in form.lines:
            joined = [other.outline for part in line.under for other in parts[part]]
            routes[line.id] = line_routes(line, nearer + joined, max(SPECK * unit_px, smallest_shape(style)))

    walk = [route for line_id in walk_order(parts) for route in oriented(line_id, routes[line_id])]
    fills = list(figure.fills)
    if figure.hair != "none" and whole(routes.get("hair", [])):
        fills.insert(0, Fill(area="hair", kind=figure.hair))
    covers: list[Route] = []
    if style.occlusion.mode == "whiteout":
        covers = [cover_route(form) for form in forms]
    cover = tuple(route.id for route in covers) + figure.cover
    return Drawing(id=figure.id, routes=(*covers, *walk, *figure.routes), fills=tuple(fills), cover=cover)


def body_parts(figure: Figure, skeleton: Skeleton, facing: str, level: str) -> dict[str, list[Form]]:
    """The forms of each body part, back to front within the part."""
    unit_px = figure.head_px
    parts = {
        "head": head_forms(skeleton, unit_px, facing, figure.face, figure.hair != "none"),
        "torso": [torso_form(skeleton, unit_px, figure.body)],
    }
    for side in SIDES:
        hand: Hand = figure.left_hand if side == "left" else figure.right_hand
        shows = hand.shows or default_hand_face(side, facing, hand_raised(side, skeleton))
        arm = [arm_form(side, skeleton, unit_px, figure.body)]
        if shows != "none":
            arm += hand_forms(side, skeleton, unit_px, hand, shows, level)
        parts[f"{side}_arm"] = arm
        parts[f"{side}_leg"] = [leg_form(side, skeleton, unit_px, figure.body), foot_form(side, skeleton, unit_px)]
    return parts


def default_hand_face(side: str, facing: str, raised: bool) -> str:
    """Which face of a hand the viewer sees when the scene does not say. A hanging hand of
    a figure seen from the front shows its back (thumb towards the body), from behind its
    palm; in profile the near hand shows its back and the far one its palm. A raised hand
    (fingers pointing towards the head) shows the other face, so the thumb stays on the
    body's side."""
    if in_profile(facing):
        back = side == near_side(facing)
    else:
        back = not from_behind(facing)
    return "back" if back != raised else "palm"


def hand_raised(side: str, skeleton: Skeleton) -> bool:
    fingers = sub(skeleton[joint_name(side, "tip")], skeleton[joint_name(side, "wr")])
    shoulders = mix(skeleton["L_sh"], skeleton["R_sh"], 0.5)
    hips = mix(skeleton["L_hip"], skeleton["R_hip"], 0.5)
    return dot(fingers, sub(hips, shoulders)) < 0


def part_order(figure: Figure, skeleton: Skeleton, facing: str) -> list[str]:
    """The body parts from the farthest to the nearest. With depths on the joints, by
    depth; without, from the view: the far arm and leg behind the torso, the near arm over
    it, and a leg over it only when its thigh is raised."""
    order = view_order(skeleton, figure.head_px, facing)
    if not figure.depths:
        return order
    rank = part_depths(figure.depths)
    return sorted(order, key=lambda part: -rank[part])  # sorted is stable: ties keep the view's order


def view_order(skeleton: Skeleton, head_px: float, facing: str) -> list[str]:
    near = near_side(facing)
    raised = {side: thigh_raised(side, skeleton, head_px) for side in SIDES}
    if near is None:
        hanging = [f"{side}_leg" for side in SIDES if not raised[side]]
        over = [f"{side}_leg" for side in SIDES if raised[side]]
        return [*hanging, "torso", "head", *over, "left_arm", "right_arm"]
    far = other_side(near)
    near_leg = f"{near}_leg"
    before = [] if raised[near] else [near_leg]
    after = [near_leg] if raised[near] else []
    return [f"{far}_arm", f"{far}_leg", *before, "torso", "head", *after, f"{near}_arm"]


def thigh_raised(side: str, skeleton: Skeleton, head_px: float) -> bool:
    hip, knee = skeleton[joint_name(side, "hip")], skeleton[joint_name(side, "kn")]
    shoulders = mix(skeleton["L_sh"], skeleton["R_sh"], 0.5)
    hips = mix(skeleton["L_hip"], skeleton["R_hip"], 0.5)
    thigh = sub(knee, hip)
    if length(thigh) < SHORT_THIGH * THIGH * head_px:
        return True
    along = dot(unit(thigh), unit(sub(hips, shoulders)))
    return math.acos(max(-1.0, min(1.0, along))) > RAISED_THIGH


def part_depths(depths: dict[str, float]) -> dict[str, float]:
    """How far each body part is (bigger = farther). A joint without a depth counts as
    being as far as the torso, and a torso without depths as being at 0. A limb is as far as the middle of its lower half; an arm
    level with the torso goes over it, as does the head."""
    given = [depths[name] for name in ("L_sh", "R_sh", "L_hip", "R_hip") if name in depths]
    torso = sum(given) / len(given) if given else 0.0

    def far(name: str) -> float:
        return depths.get(name, torso)

    head = far("nose") if "nose" in depths else (far("L_ear") + far("R_ear")) / 2
    rank = {"torso": torso, "head": head - HEAD_OVER}
    for side in SIDES:
        elbow, wrist, knee, ankle = (far(joint_name(side, j)) for j in ("el", "wr", "kn", "an"))
        rank[f"{side}_arm"] = (elbow + wrist) / 2 - ARM_OVER
        rank[f"{side}_leg"] = (knee + ankle) / 2
    return rank


def walk_order(parts: dict[str, list[Form]]) -> list[str]:
    """Line ids in the order of one walk round the body."""

    def limb(part: str) -> list[str]:
        """Down the limb's outer line, round its hand or foot, back up the inner line."""
        first, *ends = parts[part]
        outer, inner = (line.id for line in first.lines)
        return [outer, *(line.id for form in ends for line in form.lines), inner]

    head = [line.id for form in parts["head"] for line in form.lines]
    return [
        *head, *limb("right_arm"), "torso_right", *limb("right_leg"), "seat",
        *reversed(limb("left_leg")), "torso_left", *reversed(limb("left_arm")),
    ]


def oriented(line_id: str, routes: Sequence[Route]) -> list[Route]:
    """The pieces of a line in walking direction: the figure's left limbs are walked the
    other way round (up the inner line, down the outer one)."""
    if not line_id.startswith("left_"):
        return list(routes)
    return [dataclasses.replace(route, points=tuple(reversed(route.points))) for route in reversed(routes)]


def line_routes(line: FormLine, hiding: Sequence[Sequence[Point]], stub: float) -> list[Route]:
    """The visible pieces of a form's line as routes: `id`, then `id_2`, `id_3` ...
    What is left of a line that is mostly hidden, when shorter than `stub` px, is not drawn:
    the hand would make a knot of it. A short line that is all there (an eye) stays."""
    marks: tuple[Landmark, ...] = tuple(Landmark(x, y, line.detail) for x, y in line.points)
    if line.smooth:
        marks = smooth_landmarks(marks)
    routes = []
    pieces = visible_pieces(marks, hiding, 0.0)
    kept = [piece for piece in pieces if len(pieces) == 1 and len(piece) == len(marks) or piece_length(piece) >= stub]
    for k, piece in enumerate(kept):
        route_id = line.id if k == 0 else f"{line.id}_{k + 1}"
        routes.append(Route(id=route_id, points=piece, part=line.part))
    return routes


def whole(routes: Sequence[Route]) -> bool:
    """Is the line drawn in one closed piece (nothing hidden)? Only then can it bound a fill."""
    if len(routes) != 1:
        return False
    first, last = routes[0].points[0], routes[0].points[-1]
    return math.dist((first.x, first.y), (last.x, last.y)) < 1.0


def cover_route(form: Form) -> Route:
    """A form's outline as an undrawn route for the white-out."""
    marks = tuple(Landmark(x, y) for x, y in form.outline)
    return Route(id=f"{form.id}{COVER_SUFFIX}", points=marks, part=form.part, draw=False)


def route_outline(route: Route) -> list[Point]:
    return [(mark.x, mark.y) for mark in route.points]


def check_own_route_ids(route_ids: Sequence[str], path: str) -> None:
    """The scene's own routes of a figure must not take a body route's id."""
    for route_id in route_ids:
        base = re.sub(r"_\d+$", "", route_id)
        if route_id in BODY_ROUTE_IDS or base in BODY_ROUTE_IDS or route_id.endswith(COVER_SUFFIX):
            raise SceneError(
                f'{path}: the id "{route_id}" is used by the figure\'s own body routes; pick another '
                "(for example with the garment's name in it)"
            )


def figure_warnings(figure: Figure, style: Style) -> list[str]:
    """What is wrong with the figure itself: an impossible body, a hand asked for in more
    detail than the style's pen can draw."""
    warnings = []
    if figure.pose is None:  # a pose's bones are right; perspective makes the near ones look longer
        warnings += bone_warnings(figure.id, full_skeleton(figure.joints, figure.head_px), figure.head_px)
    if figure.head_px < SMALL_HEAD * smallest_shape(style):
        warnings.append(
            f'"{figure.id}": head_px = {figure.head_px:g} is small for this style (its smallest shape is '
            f"{smallest_shape(style):.0f} px): the face, hands and feet will close into blots. "
            f"Make the figure bigger (head_px {SMALL_HEAD * smallest_shape(style):.0f} or more), or set face = false"
        )
    fitting = hand_level("auto", figure.head_px, narrowest_turn(style))
    if LEVELS.index(figure.hand_detail if figure.hand_detail != "auto" else fitting) > LEVELS.index(fitting):
        palm = PALM * figure.head_px
        warnings.append(
            f'"{figure.id}": hands.detail = "{figure.hand_detail}", but the hand is {palm:.0f} px across '
            f'and this style can draw it as "{fitting}" at most; the fingers will run together. '
            'Leave hands.detail at "auto", or make the figure bigger'
        )
    return warnings

