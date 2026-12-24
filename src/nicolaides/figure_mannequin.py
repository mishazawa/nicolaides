"""Joints of a named pose: a small 3D mannequin seen by a camera.

A pose is a direction for each bone. Bones of an adult's lengths are laid end to end from
the hips, and a camera a few heads away looks at the result; what comes out is the joints
on the canvas and the depth of each, which decides what covers what. Ported from the
prototype in issue #14 (`POSES`, `mannequin`).

Axes: x = the viewer's right, y = up, z = towards the viewer. Directions need not be unit
length. `L_` and `R_` are the mannequin's own left and right; it faces the viewer unless
the pose turns it.
"""

import math
from dataclasses import dataclass

from .base_types import Point
from .figure_skeleton import FOREARM, HEEL, HEEL_DROP, HIPS, NOSE_AHEAD, SHIN, SHOULDERS, THIGH, TORSO, UPPER_ARM

Vector = tuple[float, float, float]

HEAD_UP = 0.85  # heads from the shoulder line to the ears
EARS = 0.33  # each ear from the middle of the head
TOE = 0.78  # ankle to toe
TOE_DROP = (0.12, 0.1)  # the toe lies lower by this × how far the foot points forward / sideways


@dataclass(frozen=True)
class Pose:
    """Bone directions. `turn`: degrees the body is turned towards the viewer's left.
    `across`: the direction from the right hip to the left one, for a body that is not
    upright; `neck` and `face` default to the torso's direction and straight ahead."""

    torso: Vector
    arms: dict[str, Vector]  # L_arm, L_fore, R_arm, R_fore
    legs: dict[str, Vector]  # L_thigh, L_shin, L_foot, R_thigh, R_shin, R_foot
    turn: float = 0.0
    across: Vector | None = None
    neck: Vector | None = None
    face: Vector | None = None


@dataclass(frozen=True)
class Camera:
    """`height`: heads above the hips. `distance`: heads from the figure (4 = strong
    perspective, 12 = calm)."""

    height: float = 1.0
    distance: float = 8.0


POSES: dict[str, Pose] = {
    "stand": Pose(
        torso=(0, 1, 0),
        arms={"L_arm": (0.25, -1, 0.05), "L_fore": (0.1, -1, 0.3), "R_arm": (-0.25, -1, 0.05), "R_fore": (-0.1, -1, 0.3)},
        legs={
            "L_thigh": (0.12, -1, 0), "L_shin": (0.03, -1, -0.05), "L_foot": (0.35, -0.1, 1),
            "R_thigh": (-0.12, -1, 0), "R_shin": (-0.03, -1, -0.05), "R_foot": (-0.35, -0.1, 1),
        },
    ),
    "walk": Pose(
        torso=(0.05, 1, 0.1), turn=50,
        arms={"L_arm": (-0.3, -1, -0.5), "L_fore": (0.2, -1, 0.1), "R_arm": (0.2, -1, 0.6), "R_fore": (0.4, -0.4, 0.8)},
        legs={
            "L_thigh": (0.4, -1, 0.35), "L_shin": (0.1, -1, 0.0), "L_foot": (0.8, 0.15, 0.6),
            "R_thigh": (-0.35, -1, -0.3), "R_shin": (-0.7, -0.8, -0.5), "R_foot": (0.5, -0.8, 0.4),
        },
    ),
    "sit": Pose(
        torso=(-0.05, 1, -0.12), turn=20,
        arms={"L_arm": (0.35, -1, 0.2), "L_fore": (-0.1, -0.35, 1), "R_arm": (-0.35, -1, 0.2), "R_fore": (0.1, -0.35, 1)},
        legs={
            "L_thigh": (0.35, 0.08, 1), "L_shin": (0.02, -1, 0.05), "L_foot": (0.3, -0.05, 1),
            "R_thigh": (-0.4, 0.08, 1), "R_shin": (-0.05, -1, 0.05), "R_foot": (-0.3, -0.05, 1),
        },
    ),
    "sit_crossed": Pose(
        torso=(-0.05, 1, -0.2), turn=10,
        arms={"L_arm": (0.5, -1, 0.1), "L_fore": (-0.7, -0.3, 0.7), "R_arm": (-0.6, -1, 0.1), "R_fore": (-0.5, -0.5, 0.6)},
        legs={
            "L_thigh": (0.55, 0.35, 0.8), "L_shin": (-1, -0.18, 0.35), "L_foot": (-0.6, 0.5, 0.7),
            "R_thigh": (-0.15, 0.05, 1), "R_shin": (0, -1, 0.1), "R_foot": (-0.2, -0.05, 1),
        },
    ),
    "lie": Pose(
        torso=(-1, 0.06, 0), across=(0.12, 0.35, -1),
        arms={"L_arm": (0.5, -0.1, -0.9), "L_fore": (0.9, 0, -0.1), "R_arm": (0.6, -0.1, 0.8), "R_fore": (1, 0, 0.4)},
        legs={
            "L_thigh": (1, 0.1, -0.15), "L_shin": (1, -0.1, 0), "L_foot": (0.4, 1, 0.1),
            "R_thigh": (0.8, 0.65, 0.2), "R_shin": (0.6, -0.9, 0.1), "R_foot": (1, -0.1, 0.4),
        },
    ),
}
POSE_NAMES = tuple(POSES)


@dataclass(frozen=True)
class Seen:
    """What the camera sees of a mannequin: joints on the canvas, and how far each is
    (heads from the camera; bigger = farther)."""

    joints: dict[str, Point]
    depths: dict[str, float]


def mannequin(pose: Pose, at: Point, head_px: float, camera: Camera) -> Seen:
    """The pose's joints as the camera sees them, with the hips at `at` and one head
    `head_px` px tall at the hips."""
    return seen_by(pose_joints(pose), at, head_px, camera)


def pose_joints(pose: Pose) -> dict[str, Vector]:
    """The joints in 3D, in heads, the middle of the hips at the origin."""
    turn = math.radians(pose.turn)
    across = normal(pose.across or (math.cos(turn), 0.0, math.sin(turn)))
    face = pose.face or (-math.sin(turn), 0.0, math.cos(turn))
    hips: Vector = (0.0, 0.0, 0.0)
    joints: dict[str, Vector] = {}
    joints["L_hip"] = go(hips, across, HIPS / 2)
    joints["R_hip"] = go(hips, across, -HIPS / 2)
    chest = go(hips, pose.torso, TORSO)
    joints["L_sh"] = go(chest, across, SHOULDERS / 2)
    joints["R_sh"] = go(chest, across, -SHOULDERS / 2)
    head = go(chest, pose.neck or pose.torso, HEAD_UP)
    joints["L_ear"] = go(head, across, EARS)
    joints["R_ear"] = go(head, across, -EARS)
    joints["nose"] = go(head, face, NOSE_AHEAD)
    for side in ("L", "R"):
        joints[f"{side}_el"] = go(joints[f"{side}_sh"], pose.arms[f"{side}_arm"], UPPER_ARM)
        joints[f"{side}_wr"] = go(joints[f"{side}_el"], pose.arms[f"{side}_fore"], FOREARM)
        joints[f"{side}_kn"] = go(joints[f"{side}_hip"], pose.legs[f"{side}_thigh"], THIGH)
        joints[f"{side}_an"] = go(joints[f"{side}_kn"], pose.legs[f"{side}_shin"], SHIN)
        foot = normal(pose.legs[f"{side}_foot"])
        toe = go(joints[f"{side}_an"], foot, TOE)
        drop = TOE_DROP[0] * abs(foot[2]) + TOE_DROP[1] * abs(foot[0])
        joints[f"{side}_to"] = (toe[0], toe[1] - drop, toe[2])
        heel = go(joints[f"{side}_an"], foot, -HEEL)
        joints[f"{side}_he"] = (heel[0], heel[1] - HEEL_DROP, heel[2])
    return joints


def seen_by(joints: dict[str, Vector], at: Point, head_px: float, camera: Camera) -> Seen:
    """Perspective view from a camera `camera.height` above the hips and `camera.distance`
    in front of them, looking at the hips."""
    pitch = math.atan2(camera.height, camera.distance)
    far = math.hypot(camera.height, camera.distance)
    points: dict[str, Point] = {}
    depths: dict[str, float] = {}
    for name, (x, y, z) in joints.items():
        below = y - camera.height
        away = camera.distance - z
        up = below * math.cos(pitch) + away * math.sin(pitch)
        depth = away * math.cos(pitch) - below * math.sin(pitch)
        size = head_px * far / depth
        points[name] = (at[0] + x * size, at[1] - up * size)
        depths[name] = depth
    return Seen(points, depths)


def normal(v: Vector) -> Vector:
    size = math.hypot(*v)
    return (v[0] / size, v[1] / size, v[2] / size)


def go(start: Vector, direction: Vector, distance: float) -> Vector:
    """`distance` from `start` along `direction`."""
    d = normal(direction)
    return (start[0] + d[0] * distance, start[1] + d[1] * distance, start[2] + d[2] * distance)
