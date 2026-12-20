"""Base value types: points, landmarks and rendered ink. Import them via `nicolaides.types`."""

from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class Landmark:
    """A rough point the hand steers through. detail >= 0.6 = fine work (slower, less drift)."""

    x: float
    y: float
    detail: float = 0.3


@dataclass(frozen=True)
class InkPath:
    """One filled polygon of ink (a chunk of a stroke, a white-out stroke, a dot)."""

    points: tuple[Point, ...]
    color: str
    opacity: float = 1.0


@dataclass(frozen=True)
class SubjectInk:
    """Everything drawn for one subject, in draw order.

    `lines` is the number of pen-down strokes (written to SVG as `data-lines`); with
    `continuity.mode = "one_line_per_subject"` it is 1 for every subject except text.
    """

    id: str
    kind: str
    paths: tuple[InkPath, ...]
    lines: int
