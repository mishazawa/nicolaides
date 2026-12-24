"""A figure's head as forms: the skull, a few face marks, a cap of hair.

The head stands on the line from the neck to the middle of the head, so tilting it is
moving the ears or the nose. Shapes are in the head's own frame, in heads from its
centre: `a` towards the side the figure looks to (the viewer's right when it looks
straight at the viewer or away), `b` up.
"""

from .base_types import Point
from .figure_forms import Form, FormLine
from .figure_skeleton import Skeleton, facing_side, from_behind, in_profile
from .plane import frame_point, sub, unit

FACE_DETAIL = 0.8
Shape = tuple[tuple[float, float], ...]

# Seen from the front or the back: an egg, wider at the temples.
EGG: Shape = (
    (0.0, 0.5), (0.35, 0.38), (0.41, 0.03), (0.31, -0.32), (0.0, -0.5),
    (-0.31, -0.32), (-0.41, 0.03), (-0.35, 0.38), (0.0, 0.5),
)
EYE: Shape = ((-0.07, -0.02), (0.0, 0.01), (0.07, -0.02))  # an upper lid, about its own middle
EYES_APART = 0.17  # each eye from the middle of the face
NOSE: Shape = ((0.0, -0.05), (-0.03, -0.19), (0.04, -0.21))
MOUTH: Shape = ((-0.12, -0.33), (0.0, -0.36), (0.12, -0.33))
TURNED_FACE = 0.09  # a three-quarter view moves the face this far to the side it looks to
TURNED_EYE = 0.7  # ... and narrows the far eye to this
TURNED_NOSE: Shape = ((0.0, -0.05), (0.08, -0.2), (0.0, -0.22))
HAIR_FRONT: Shape = (
    (-0.43, 0.01), (-0.45, 0.42), (0.0, 0.62), (0.45, 0.42), (0.43, 0.01),
    (0.31, 0.26), (0.0, 0.21), (-0.24, 0.30), (-0.43, 0.01),
)
HAIR_BACK: Shape = (
    (-0.43, -0.2), (-0.46, 0.4), (0.0, 0.62), (0.46, 0.4), (0.43, -0.2), (0.2, -0.36), (-0.2, -0.36), (-0.43, -0.2),
)

# In profile: the front of the face with its steps (brow, nose, lips, chin), the jaw back
# towards the ear, and the skull over the top to the nape.
PROFILE: Shape = (
    (0.26, 0.43), (0.41, 0.19), (0.43, 0.05), (0.58, -0.13), (0.45, -0.18),
    (0.48, -0.27), (0.44, -0.35), (0.41, -0.45), (0.26, -0.52),
)
JAW: Shape = ((0.26, -0.52), (0.04, -0.43), (-0.12, -0.25))
SKULL: Shape = ((-0.25, -0.39), (-0.44, -0.21), (-0.52, 0.11), (-0.34, 0.45), (0.0, 0.55), (0.26, 0.43))
PROFILE_EYE: Shape = ((0.23, 0.05), (0.30, 0.02), (0.37, 0.03))
PROFILE_MOUTH: Shape = ((0.36, -0.30), (0.46, -0.28))
HAIR_PROFILE: Shape = (
    (0.28, 0.45), (0.0, 0.58), (-0.36, 0.47), (-0.55, 0.11), (-0.46, -0.22), (-0.26, -0.41),
    (-0.16, -0.15), (-0.08, 0.09), (0.12, 0.21), (0.28, 0.45),
)


def head_forms(skeleton: Skeleton, head_px: float, facing: str, face: bool, hair: bool) -> list[Form]:
    """The head as forms, back to front: the skull with the face, then the hair."""
    centre = skeleton["head"]
    up = unit(sub(centre, skeleton["neck"]), (0.0, -1.0))
    side = facing_side(facing)
    right = (-up[1], up[0])  # up the page -> the viewer's right
    towards = right if side >= 0 else (-right[0], -right[1])

    def placed(shape: Shape, shift: float = 0.0) -> tuple[Point, ...]:
        return tuple(frame_point(centre, towards, up, (a + shift) * head_px, b * head_px) for a, b in shape)

    def mark(name: str, shape: Shape, shift: float = 0.0, part: str = "head") -> FormLine:
        return FormLine(name, placed(shape, shift), part=part, smooth=False, detail=FACE_DETAIL)

    if in_profile(facing):
        lines = [
            FormLine("skull", placed(SKULL), part="head"),
            FormLine("profile", placed(PROFILE), part="head", smooth=False),
            FormLine("jaw", placed(JAW), part="head"),
        ]
        if face:
            lines += [mark("eye", PROFILE_EYE, part="eye"), mark("mouth", PROFILE_MOUTH)]
        forms = [Form("head", placed((*SKULL, *PROFILE[1:], *JAW[1:])), tuple(lines), part="head")]
        hair_shape = HAIR_PROFILE
    else:
        lines = [FormLine("head", placed(EGG), part="head")]
        turn = TURNED_FACE * abs(side)
        if face and not from_behind(facing):
            narrow = TURNED_EYE if side else 1.0
            far_eye = tuple((a * narrow - EYES_APART * narrow, b) for a, b in EYE)
            near_eye = tuple((a + EYES_APART, b) for a, b in EYE)
            lines += [
                mark("eye_far", far_eye, turn, part="eye"),
                mark("eye_near", near_eye, turn, part="eye"),
                mark("nose", TURNED_NOSE if side else NOSE, turn),
                mark("mouth", MOUTH, turn),
            ]
        forms = [Form("head", placed(EGG[:-1]), tuple(lines), part="head")]
        hair_shape = HAIR_BACK if from_behind(facing) else HAIR_FRONT
    if hair:
        outline = placed(hair_shape)
        forms.append(Form("hair", outline[:-1], (FormLine("hair", outline, part="head"),), part="head"))
    return forms
