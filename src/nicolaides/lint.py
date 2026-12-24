"""Warnings about a scene that is valid but will not draw well in a given style.

`check` and every render report them. They are about structure, not taste: a form too small
for the pen comes out as a blot, a long travel of a one-line pen reads as an extra limb, a
landmark off the canvas is cut. Nothing here stops a render.
"""

import math
from collections.abc import Sequence

from .base_types import Landmark
from .scene import canvas_size
from .scene_types import Drawing, Route, Scene, Shadow, ToneZone
from .style_types import Style

SMALLEST_SHAPE_WIDTHS = 3.0  # a form narrower than this many line widths closes into a blot
SMALLEST_SHAPE_TURNS = 2.0  # ... or than this many turning radii of the hand
U_TURN_WIDTHS = 1.5  # a U-turn tighter than this many line widths fills with ink
LINE_GAP_WIDTHS = 2.5  # two lines closer than this many line widths merge
LONG_TRAVEL = 0.3  # one-line styles: a travel longer than this share of the drawing shows
SHORT_TRAVEL = 40.0  # px: a travel shorter than this never reads as a line of its own
MIN_SHAPE_POINTS = 4  # a route with fewer landmarks is a stroke, not a form
U_TURN = math.radians(135)  # the line comes back against itself by more than this


def smallest_shape(style: Style) -> float:
    """px: the narrowest form (a finger, an eye) this style draws as a form."""
    turning = SMALLEST_SHAPE_TURNS * style.line.step / max(style.line.max_turn, 0.05)
    return max(SMALLEST_SHAPE_WIDTHS * style.nib.base_width, turning)


def narrowest_turn(style: Style) -> float:
    """px: the narrowest U-turn (the tip of a finger, the gap between two) that stays open."""
    return max(U_TURN_WIDTHS * style.nib.base_width, style.line.step / max(style.line.max_turn, 0.05))


def line_gap(style: Style) -> float:
    """px: how far apart two lines must be to stay two lines."""
    return LINE_GAP_WIDTHS * style.nib.base_width


def limits_text(style: Style) -> str:
    """The style's limits as a line for an agent composing a scene."""
    one_line = style.continuity.mode != "free"
    pen = "never lifts inside a subject: order routes as one walk" if one_line else "lifts between routes"
    return (
        f"Limits: line {style.nib.base_width:g} px wide; smallest shape {smallest_shape(style):.0f} px "
        f"and narrowest fingertip or gap {narrowest_turn(style):.0f} px (simplify or enlarge anything smaller); keep parallel lines {line_gap(style):.0f} px apart; "
        f"the pen {pen}."
    )


def scene_warnings(scene: Scene, style: Style) -> list[str]:
    """Every warning for `scene` drawn in `style`, in file order."""
    width, height = canvas_size(scene, style)
    warnings: list[str] = []
    for subject in scene.subjects:
        if isinstance(subject, Drawing):
            marks = [mark for route in subject.routes for mark in route.points]
            warnings += small_shape_warnings(subject, style)
            warnings += travel_warnings(subject, style)
        elif isinstance(subject, (Shadow, ToneZone)):
            marks = list(subject.points)
        else:
            continue
        outside = [m for m in marks if not (0 <= m.x <= width and 0 <= m.y <= height)]
        if outside:
            first = outside[0]
            warnings.append(
                f'"{subject.id}": {len(outside)} of {len(marks)} landmarks are outside the canvas '
                f"{width}x{height} (first: [{first.x:g}, {first.y:g}]); what is outside is cut"
            )
    return warnings


def small_shape_warnings(drawing: Drawing, style: Style) -> list[str]:
    """Inked routes with a form under the style's smallest shape: a closed loop that small,
    or a U-turn that narrow (a finger, a tooth of a comb). One warning per route."""
    warnings = []
    for route in drawing.routes:
        if not route.draw or len(route.points) < MIN_SHAPE_POINTS:
            continue
        limit = smallest_shape(style)
        marks = [mark for mark in route.points if not mark.passing]
        size = loop_size(marks)
        what = "the closed form"
        if size is None or size >= limit:
            size = narrowest_u_turn(marks)
            what = "a U-turn (a fingertip, or the gap between two fingers)"
            limit = narrowest_turn(style)
        if size is not None and size < limit:
            warnings.append(
                f'"{drawing.id}" route "{route.id}": {what} is {size:.0f} px across, under what this '
                f"style can draw ({limit:.0f} px), and will close into a blot or a knot. "
                "Make it bigger, or simplify it (one stroke, a mitten for a hand)"
            )
    return warnings


def loop_size(marks: Sequence[Landmark]) -> float | None:
    """The longer side of a route that ends where it started, None for an open route."""
    if len(marks) < MIN_SHAPE_POINTS or math.dist((marks[0].x, marks[0].y), (marks[-1].x, marks[-1].y)) > 1.0:
        return None
    return max(max(m.x for m in marks) - min(m.x for m in marks), max(m.y for m in marks) - min(m.y for m in marks))


def narrowest_u_turn(marks: Sequence[Landmark]) -> float | None:
    """The shortest tip among the route's U-turns, None when it has none. A U-turn is three
    segments in a row where the third runs back against the first; its tip is the middle one."""
    tips = []
    for a, b, c, d in zip(marks, marks[1:], marks[2:], marks[3:]):
        into = math.atan2(b.y - a.y, b.x - a.x)
        out = math.atan2(d.y - c.y, d.x - c.x)
        turned = abs((out - into + math.pi) % (2 * math.pi) - math.pi)
        if turned > U_TURN:
            tips.append(math.dist((b.x, b.y), (c.x, c.y)))
    return min(tips) if tips else None


def travel_warnings(drawing: Drawing, style: Style) -> list[str]:
    """One-line styles: jumps between consecutive routes long enough to read as a line."""
    if style.continuity.mode == "free":
        return []
    routes = [route for route in drawing.routes if route.draw and route.ink == "black" and route.points]
    marks = [mark for route in routes for mark in route.points]
    if len(routes) < 2:
        return []
    diagonal = math.hypot(max(m.x for m in marks) - min(m.x for m in marks), max(m.y for m in marks) - min(m.y for m in marks))
    limit = max(SHORT_TRAVEL, LONG_TRAVEL * diagonal)
    warnings = []
    for previous, route in zip(routes, routes[1:]):
        travel = jump(previous, route)
        if travel > limit:
            warnings.append(
                f'"{drawing.id}": the pen travels {travel:.0f} px from the end of "{previous.id}" to the '
                f'start of "{route.id}", and in this one-line style that line shows. Reorder the routes '
                "so each starts near where the last one ended"
            )
    return warnings


def jump(previous: Route, route: Route) -> float:
    end, start = previous.points[-1], route.points[0]
    return math.dist((end.x, end.y), (start.x, start.y))
