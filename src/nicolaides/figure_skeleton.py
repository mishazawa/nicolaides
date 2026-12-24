"""A figure's skeleton: the joint names, the lengths of an adult in heads, where a joint
the scene left out goes, and how the figure is seen.

Joint names are the short ones a pose detector's export uses (`L_sh`, `R_kn`, `nose` ...),
so detected joints go into a scene as they are. `L_` and `R_` are the figure's own left
and right. One head (crown to chin) is the unit; a standing adult is 7.5 heads tall. The
numbers here are the reference the drawing skill points at (skills/nicolaides/figures.md).
"""

from collections.abc import Mapping

from .base_types import Point
from .plane import add, dot, length, mix, sub, turned, unit

SIDES = ("left", "right")
REQUIRED_JOINTS = ("L_sh", "R_sh", "L_hip", "R_hip")
HEAD_JOINTS = ("nose", "L_ear", "R_ear")  # at least one of them
LIMB_JOINTS = tuple(
    f"{letter}_{name}" for name in ("el", "wr", "tip", "kn", "an", "he", "to") for letter in ("L", "R")
)
JOINTS = (*HEAD_JOINTS, "neck", *REQUIRED_JOINTS, *LIMB_JOINTS)

# Lengths in heads. A bone may look shorter on the page (it points at the viewer), never longer.
SHOULDERS = 1.5  # joint to joint, seen from the front
HIPS = 0.84
TORSO = 2.2  # shoulder line to hip joints
UPPER_ARM = 1.35
FOREARM = 1.15
HAND = 0.75  # wrist to the tip of the middle finger
PALM = 0.4  # across the palm
THIGH = 1.85
SHIN = 1.8
FOOT = 1.1  # heel to toe, seen from the side
SOLE = 0.2  # the sole lies this far below the ankle joint
HEEL = 0.2  # the heel joint is this far behind the ankle ...
HEEL_DROP = 0.12  # ... and this far below it
NECK = 0.15  # the pit of the neck sits this far above the shoulder line
HEAD_ABOVE_SHOULDERS = 0.85  # the ears above the shoulder line
NOSE_AHEAD = 0.45  # the tip of the nose ahead of the line between the ears
NOSE_BELOW = 0.08  # ... and below it

BONES = {  # bone -> (joint it starts at, joint it ends at, length in heads)
    "upper arm": ("sh", "el", UPPER_ARM),
    "forearm": ("el", "wr", FOREARM),
    "thigh": ("hip", "kn", THIGH),
    "shin": ("kn", "an", SHIN),
}
TOO_LONG = 1.2  # warnings: × a bone's length (a drawing is not a measurement)
TOO_SHORT = 0.1  # warnings: heads

HANG_OUT = 0.1  # heads: a hanging wrist sits this far out from under its shoulder
ELBOW_BEND = 0.06  # a missing elbow leaves the straight line by this share of its length
KNEE_BEND = 0.03
STRAIGHT_KNEE = 0.012  # seen from the front or the back
FRONT_FOOT = (0.3, 0.12)  # toe from the ankle: heads along the shin, heads outward
BACK_FOOT = (0.22, 0.08)
SIDE_FOOT = (0.12, 0.8)  # heads along the shin, heads forward
TURNED_FOOT = (0.2, 0.62)  # three-quarter views
PROFILE_FROM = 0.75  # the nose this far (× NOSE_AHEAD) to one side of the ears: a profile
TURNED_FROM = 0.25  # ... a three-quarter view

Skeleton = dict[str, Point]


def joint_name(side: str, joint: str) -> str:
    """("left", "sh") -> "L_sh"."""
    return f"{'L' if side == 'left' else 'R'}_{joint}"


def other_side(side: str) -> str:
    return "right" if side == "left" else "left"


def head_centre(joints: Mapping[str, Point], head_px: float) -> Point:
    """The middle of the head: between the ears, or just above a nose without ears."""
    ears = [joints[name] for name in ("L_ear", "R_ear") if name in joints]
    if len(ears) == 2:
        return mix(ears[0], ears[1], 0.5)
    if ears:
        return ears[0]
    shoulders = mix(joints["L_sh"], joints["R_sh"], 0.5)
    return add(joints["nose"], unit(sub(joints["nose"], shoulders), (0.0, -1.0)), NOSE_BELOW * head_px)


def seen_from(joints: Mapping[str, Point], head_px: float) -> str:
    """How the figure is seen, from its joints: front | front_right | right | back_right |
    back | back_left | left | front_left (the side it looks to is the viewer's).

    The nose to one side of the ears is a turned head; the figure's left shoulder on the
    viewer's left is a figure seen from behind."""
    shoulders = mix(joints["L_sh"], joints["R_sh"], 0.5)
    hips = mix(joints["L_hip"], joints["R_hip"], 0.5)
    centre = head_centre(joints, head_px)
    up = unit(sub(centre, shoulders), unit(sub(shoulders, hips), (0.0, -1.0)))
    right = (-up[1], up[0])  # up the page -> the viewer's right
    turn = 0.0
    if "nose" in joints:
        turn = dot(sub(joints["nose"], centre), right) / (NOSE_AHEAD * head_px)
    behind = dot(sub(joints["L_sh"], joints["R_sh"]), right) < -0.2 * head_px
    if abs(turn) >= PROFILE_FROM:
        return "right" if turn > 0 else "left"
    depth = "back" if behind else "front"
    if abs(turn) >= TURNED_FROM:
        return f"{depth}_{'right' if turn > 0 else 'left'}"
    return depth


def facing_side(facing: str) -> int:
    """+1 when the figure looks towards the viewer's right, -1 left, 0 straight at or away."""
    if facing.endswith("right"):
        return 1
    if facing.endswith("left"):
        return -1
    return 0


def from_behind(facing: str) -> bool:
    return facing.startswith("back")


def in_profile(facing: str) -> bool:
    return facing in ("left", "right")


def near_side(facing: str) -> str | None:
    """The figure's own side that is nearer to the viewer; None seen straight on."""
    side = facing_side(facing)
    if side == 0:
        return None
    return "right" if side > 0 else "left"


def full_skeleton(joints: Mapping[str, Point], head_px: float) -> Skeleton:
    """Every joint the forms need: the given ones as they are, the others placed from them.
    Adds "head", the middle of the head."""
    facing = seen_from(joints, head_px)
    skeleton: Skeleton = dict(joints)
    skeleton["head"] = head_centre(joints, head_px)
    shoulders = mix(joints["L_sh"], joints["R_sh"], 0.5)
    hips = mix(joints["L_hip"], joints["R_hip"], 0.5)
    spine = unit(sub(hips, shoulders))
    if "neck" not in skeleton:
        skeleton["neck"] = add(shoulders, unit(sub(skeleton["head"], shoulders), (0.0, -1.0)), NECK * head_px)
    look = (float(facing_side(facing)), 0.0)
    for side in SIDES:
        name = {joint: joint_name(side, joint) for joint in ("sh", "el", "wr", "tip", "hip", "kn", "an", "he", "to")}
        shoulder, hip = joints[name["sh"]], joints[name["hip"]]
        out_arm = unit(sub(shoulder, shoulders), (0.0, 0.0))
        out_leg = unit(sub(hip, hips), (0.0, 0.0))
        if name["wr"] not in skeleton:
            hanging = add(shoulder, spine, (UPPER_ARM + FOREARM) * 0.98 * head_px)
            skeleton[name["wr"]] = add(hanging, out_arm, HANG_OUT * head_px)
        if name["an"] not in skeleton:
            skeleton[name["an"]] = add(hip, spine, (THIGH + SHIN) * 0.99 * head_px)
        wrist, ankle = skeleton[name["wr"]], skeleton[name["an"]]
        if name["el"] not in skeleton:
            back = add(out_arm, look, -1.0)  # elbows point outward and backward
            skeleton[name["el"]] = bent_joint(shoulder, wrist, UPPER_ARM / (UPPER_ARM + FOREARM), ELBOW_BEND, back)
        if name["kn"] not in skeleton:
            bend = KNEE_BEND if look[0] else STRAIGHT_KNEE
            forward = look if look[0] else out_leg  # knees point forward
            skeleton[name["kn"]] = bent_joint(hip, ankle, THIGH / (THIGH + SHIN), bend, forward)
        if name["tip"] not in skeleton:
            along = unit(sub(wrist, skeleton[name["el"]]), spine)
            skeleton[name["tip"]] = add(wrist, along, HAND * head_px)
        shin = unit(sub(ankle, skeleton[name["kn"]]), spine)
        if name["to"] not in skeleton:
            skeleton[name["to"]] = default_toe(ankle, shin, out_leg, facing, head_px)
        if name["he"] not in skeleton:
            toe = skeleton[name["to"]]
            back = unit(sub(ankle, toe), (0.0, 0.0))
            skeleton[name["he"]] = add(add(ankle, back, HEEL * head_px), shin, HEEL_DROP * head_px)
    return skeleton


def bent_joint(start: Point, end: Point, share: float, bend: float, towards: Point) -> Point:
    """The middle joint of a limb: at `share` of the way from start to end, moved off the
    straight line by `bend` × its length, to the side `towards` points to."""
    line = sub(end, start)
    across = turned(unit(line))
    if dot(across, towards) < 0:
        across = (-across[0], -across[1])
    return add(mix(start, end, share), across, bend * length(line))


def default_toe(ankle: Point, shin: Point, outward: Point, facing: str, head_px: float) -> Point:
    """The tip of the foot: forward of the shin in a side view, a little down and outward
    seen from the front."""
    side = facing_side(facing)
    if side == 0:
        down, out = BACK_FOOT if from_behind(facing) else FRONT_FOOT
        return add(add(ankle, shin, down * head_px), outward, out * head_px)
    down, ahead = SIDE_FOOT if in_profile(facing) else TURNED_FOOT
    forward = turned(shin)
    return add(add(ankle, shin, down * head_px), forward, ahead * head_px * side)


def bone_warnings(figure_id: str, skeleton: Skeleton, head_px: float) -> list[str]:
    """Joints that make an impossible body. A bone that looks shorter than it is points at
    the viewer and is fine; one that is longer, or has no length at all, is not."""
    warnings = []
    for side in SIDES:
        for bone, (start, end, heads) in BONES.items():
            first, second = joint_name(side, start), joint_name(side, end)
            size = length(sub(skeleton[second], skeleton[first])) / head_px
            if size > heads * TOO_LONG:
                warnings.append(
                    f'"{figure_id}": the {side} {bone} ({first} to {second}) is {size:.2f} heads long, '
                    f"more than a body has ({heads:g}); move {second} closer to {first}, or make head_px bigger"
                )
            elif size < TOO_SHORT:
                warnings.append(
                    f'"{figure_id}": the {side} {bone} has no length ({first} and {second} are at the '
                    "same place); even a limb that points at the viewer shows a little"
                )
    shoulders = mix(skeleton["L_sh"], skeleton["R_sh"], 0.5)
    hips = mix(skeleton["L_hip"], skeleton["R_hip"], 0.5)
    torso = length(sub(hips, shoulders)) / head_px
    if dot(sub(hips, shoulders), sub(shoulders, skeleton["head"])) < 0:
        warnings.append(
            f'"{figure_id}": the hips are on the head\'s side of the shoulders; a body goes head, '
            "shoulders, hips in that order"
        )
    elif torso > TORSO * TOO_LONG:
        warnings.append(
            f'"{figure_id}": shoulders to hips is {torso:.2f} heads, more than a body has ({TORSO:g}); '
            "move the hips up, or make head_px bigger"
        )
    neck = length(sub(skeleton["head"], shoulders)) / head_px
    if neck > HEAD_ABOVE_SHOULDERS * 1.6:
        warnings.append(
            f'"{figure_id}": the head is {neck:.2f} heads above the shoulder line, the neck will be '
            f"too long (about {HEAD_ABOVE_SHOULDERS:g} is right)"
        )
    width = length(sub(skeleton["L_sh"], skeleton["R_sh"])) / head_px
    if width > SHOULDERS * TOO_LONG:
        warnings.append(
            f'"{figure_id}": the shoulders are {width:.2f} heads apart, more than a body has '
            f"({SHOULDERS:g}); move them closer, or make head_px bigger"
        )
    return warnings
