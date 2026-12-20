# STUB: replaced by the compose step
"""Turn a scene into ink, subject by subject, in draw order.

This temporary stub draws every subject as thin straight polygons so the edges (SVG, PNG,
CLI, MCP) can be tested end to end. The real compose step drives the hand instead.
"""

import math

from .base_types import InkPath, Landmark, Point, SubjectInk
from .scene import canvas_size, draw_order, frame_box
from .scene_types import Bubble, Drawing, Frame, Scene, Shadow, Subject, Text
from .style_types import Style

HALF_WIDTH = 0.8


def compose_scene(scene: Scene, style: Style, seed: int) -> tuple[SubjectInk, ...]:
    """Ink for every subject, in draw order (later is on top)."""
    canvas = canvas_size(scene, style)
    return tuple(compose_subject(s, style, canvas) for s in draw_order(scene.subjects, style))


def compose_subject(subject: Subject, style: Style, canvas: tuple[int, int]) -> SubjectInk:
    polylines = subject_polylines(subject, canvas)
    ink = style.palette.ink
    paths = tuple(InkPath(thin_polygon(line), ink) for line in polylines)
    one_line = style.continuity.mode != "free" and subject.kind != "text"
    lines = 1 if one_line else len(polylines)
    return SubjectInk(id=subject.id, kind=subject.kind, paths=paths, lines=lines)


def subject_polylines(subject: Subject, canvas: tuple[int, int]) -> list[list[Point]]:
    if isinstance(subject, Drawing):
        return [landmark_points(route.points) for route in subject.routes]
    if isinstance(subject, Frame):
        return [box_outline(frame_box(subject, canvas))]
    if isinstance(subject, Bubble):
        return [box_outline(subject.box) + [subject.tail]]
    if isinstance(subject, Shadow):
        return [landmark_points(subject.points)]
    if isinstance(subject, Text):
        x, y = subject.at
        width = 14.0 * max(len(line) for line in subject.text.split("\n"))
        return [[(x - width / 2, y), (x + width / 2, y)]]
    raise TypeError(f"unknown subject {subject!r}")


def landmark_points(landmarks: tuple[Landmark, ...]) -> list[Point]:
    return [(p.x, p.y) for p in landmarks]


def box_outline(box: tuple[float, float, float, float]) -> list[Point]:
    x0, y0, x1, y1 = box
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def thin_polygon(points: list[Point]) -> tuple[Point, ...]:
    """The polyline offset by HALF_WIDTH to each side, as one closed polygon."""
    left: list[Point] = []
    right: list[Point] = []
    for i, (x, y) in enumerate(points):
        nx, ny = points[min(i + 1, len(points) - 1)]
        px, py = points[max(i - 1, 0)]
        dx, dy = nx - px, ny - py
        length = math.hypot(dx, dy) or 1.0
        ox, oy = -dy / length * HALF_WIDTH, dx / length * HALF_WIDTH
        left.append((x + ox, y + oy))
        right.append((x - ox, y - oy))
    return tuple(left + right[::-1])
