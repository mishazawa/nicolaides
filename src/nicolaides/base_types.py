"""Base value types: points, landmarks and rendered ink. Import them via `nicolaides.types`."""

from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class Landmark:
    """A rough point the hand steers through. detail >= 0.6 = fine work (slower, less drift).

    `passing`: a point between two given landmarks (`smooth_curve.py`); it only shows the way.
    """

    x: float
    y: float
    detail: float = 0.3
    passing: bool = False


@dataclass(frozen=True)
class InkPath:
    """One filled polygon of ink (a chunk of a stroke, a white-out stroke, a dot)."""

    points: tuple[Point, ...]
    color: str
    opacity: float = 1.0


@dataclass(frozen=True)
class SubjectInk:
    """Everything drawn for one subject, in draw order.

    `lines` (SVG `data-lines`) is the number of pen-down ink strokes of the subject's line
    work; white strokes, solid-black scribbles and bubble lettering are not counted, a text
    subject counts its letter strokes (see compose.py). With `continuity.mode =
    "one_line_per_subject"` it is 1 for every subject except text. The background group
    (id and kind `background`) has 0.
    """

    id: str
    kind: str
    paths: tuple[InkPath, ...]
    lines: int
