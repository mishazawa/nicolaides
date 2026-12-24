"""Joints of a person in a photo, as a `figure` subject ready to paste into a scene.

An optional tool at the edge of the engine: the only module that imports `mediapipe`,
which is not a dependency (install the `photo` extra). The engine itself never needs it.

A detector finds a whole figure in good light well. It invents the joints of a half-hidden
or crossed limb, and its confidence does not tell: a wrong wrist can come with 0.93. So
the output is a first guess to look at, not a measurement.
"""

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .base_types import Point
from .figure_skeleton import SHOULDERS, THIGH, TORSO

INSTALL = "pip install 'nicolaides[photo]'   (or: uv sync --extra photo)"
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/"
    "pose_landmarker_heavy.task"
)
MODEL_ENV = "NICOLAIDES_POSE_MODEL"
DEFAULT_MODEL = Path.home() / ".cache" / "nicolaides" / "pose_landmarker_heavy.task"
MIN_CONFIDENCE = 0.5
MIN_DETECTION = 0.3

# MediaPipe pose landmark index -> joint name. "Left" is the person's own left there too.
POSE_JOINTS = {
    0: "nose", 7: "L_ear", 8: "R_ear", 11: "L_sh", 12: "R_sh", 13: "L_el", 14: "R_el", 15: "L_wr", 16: "R_wr",
    23: "L_hip", 24: "R_hip", 25: "L_kn", 26: "R_kn", 27: "L_an", 28: "R_an", 29: "L_he", 30: "R_he",
    31: "L_to", 32: "R_to",
}
NEEDED = ("L_sh", "R_sh", "L_hip", "R_hip")  # a figure cannot be built without these

PoseLandmark = tuple[float, float, float]  # x and y as shares of the image, visibility 0..1


class PhotoJointsError(Exception):
    """The tool cannot run (no mediapipe, no model, no person): the message says what to do."""


@dataclass(frozen=True)
class JointGuess:
    name: str
    point: Point  # canvas px
    confidence: float


def joints_from_landmarks(
    landmarks: Sequence[PoseLandmark], width: float, height: float, scale: float = 1.0
) -> list[JointGuess]:
    """The detector's 33 landmarks as named joints in canvas px (image px × `scale`)."""
    guesses = []
    for index, name in POSE_JOINTS.items():
        x, y, visibility = landmarks[index]
        guesses.append(JointGuess(name, (x * width * scale, y * height * scale), visibility))
    return guesses


def estimated_head_px(joints: dict[str, Point]) -> float:
    """px per head from the bones that are there: the largest of shoulders, torso and thighs
    against their lengths in heads (a bone seen at an angle looks shorter, never longer)."""

    def span(a: str, b: str) -> float:
        if a not in joints or b not in joints:
            return 0.0
        return ((joints[a][0] - joints[b][0]) ** 2 + (joints[a][1] - joints[b][1]) ** 2) ** 0.5

    return max(
        span("L_sh", "R_sh") / SHOULDERS,
        span("L_sh", "L_hip") / TORSO,
        span("R_sh", "R_hip") / TORSO,
        span("L_hip", "L_kn") / THIGH,
        span("R_hip", "R_kn") / THIGH,
    )


def figure_toml(guesses: Sequence[JointGuess], subject_id: str = "person", min_confidence: float = MIN_CONFIDENCE) -> str:
    """A `[[subjects]]` table of kind "figure". Joints under `min_confidence` are written
    as comments, so the engine places them from the others; the four the figure cannot do
    without are kept and marked."""
    kept = {g.name: g.point for g in guesses if g.confidence >= min_confidence or g.name in NEEDED}
    lines = [
        "# Joints found in a photo. Look at the render: a detector can be wrong with high confidence,",
        "# above all on hidden, crossed or cropped limbs. Move a joint that is wrong, or delete it.",
        "[[subjects]]",
        f'id = "{subject_id}"',
        'kind = "figure"',
        f"head_px = {estimated_head_px(kept):.0f}   # estimated from shoulders, torso and thighs",
        "[subjects.joints]",
    ]
    for guess in guesses:
        entry = f"{guess.name} = [{guess.point[0]:.0f}, {guess.point[1]:.0f}]"
        if guess.confidence >= min_confidence:
            lines.append(f"{entry}   # confidence {guess.confidence:.2f}")
        elif guess.name in NEEDED:
            lines.append(f"{entry}   # confidence {guess.confidence:.2f}: LOW, a guess; check it")
        else:
            lines.append(f"# {entry}   # confidence {guess.confidence:.2f}: low, left out")
    return "\n".join(lines)


def model_path(given: str | None) -> Path:
    """The pose model file: `given`, else $NICOLAIDES_POSE_MODEL, else the cache."""
    path = Path(given or os.environ.get(MODEL_ENV) or DEFAULT_MODEL)
    if not path.is_file():
        raise PhotoJointsError(
            f"the pose model is not at {path}. Download it once (30 MB):\n"
            f"  mkdir -p {path.parent} && curl -L -o {path} {MODEL_URL}\n"
            f"or pass --model FILE, or set {MODEL_ENV}"
        )
    return path


def detect_pose(photo: str, model: Path) -> tuple[list[PoseLandmark], int, int]:
    """Run MediaPipe's PoseLandmarker on `photo`: (33 landmarks, image width, image height)."""
    if not Path(photo).is_file():
        raise PhotoJointsError(f"photo not found: {photo}")
    try:
        import mediapipe
        from mediapipe.tasks.python import BaseOptions, vision
    except ImportError as exc:
        raise PhotoJointsError(
            f"reading joints from a photo needs the optional package mediapipe ({exc}). Install it with:\n  {INSTALL}"
        ) from exc
    try:
        image = mediapipe.Image.create_from_file(photo)
        options = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(model)), min_pose_detection_confidence=MIN_DETECTION
        )
        with vision.PoseLandmarker.create_from_options(options) as landmarker:
            result = landmarker.detect(image)
    except OSError as exc:  # mediapipe loads system libraries (libEGL, libGLES) when first used
        raise PhotoJointsError(
            f"mediapipe could not start: {exc}. On Linux it needs the system packages libegl1 and libgles2"
        ) from exc
    except RuntimeError as exc:
        raise PhotoJointsError(f"mediapipe could not read {photo} with the model {model}: {exc}") from exc
    if not result.pose_landmarks:
        raise PhotoJointsError("no person found in the photo: place the joints yourself")
    landmarks = [(mark.x, mark.y, mark.visibility) for mark in result.pose_landmarks[0]]
    return landmarks, image.width, image.height


def photo_figure(photo: str, model: str | None, scale: float, min_confidence: float, subject_id: str) -> str:
    """The whole tool: photo file in, `figure` subject TOML out."""
    landmarks, width, height = detect_pose(photo, model_path(model))
    guesses = joints_from_landmarks(landmarks, width, height, scale)
    return f"# from {Path(photo).name}, {width}x{height} px, scale {scale:g}\n" + figure_toml(guesses, subject_id, min_confidence)
