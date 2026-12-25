"""Turn a scene into ink, subject by subject, in draw order.

Every subject gets its own RNG, `random.Random(f"{seed}:{id}")`, so editing one subject
doesn't change the others (except in `one_line` mode, where the single pen line runs through
all of them; see below). Within a subject the ink is laid in this order:

1. white-out (`occlusion.mode = "whiteout"`): white strokes over the subject's silhouette,
   so the background and the subjects drawn before it don't show through;
2. fills of a drawing (`fills`): first every solid black (scribble between two routes, then
   shine strokes), then the other fills (hatching, screentone, flat, glitter) in the order
   they are listed;
3. the line work, as `continuity.mode` says:
   - `free`: every route is its own stroke, and the pen also lifts at hairpin turns
     (a route that doubles back, like a leg drawn down and up, becomes two strokes); the
     frame is four strokes that overshoot at the corners;
   - `one_line_per_subject`: all routes of a subject are one pen line, in route order;
   - `one_line`: one pen line through every subject in draw order, never lifted; its blind
     drift carries on across subjects and the travel between them is visible. The line uses
     the RNG `"{seed}:one_line"`, so here editing one subject changes the whole line;
4. lettering (bubble text, text subjects): separate legible strokes, or in `one_line` mode
   sighted glyph routes spliced into the line (hard rule 3: no drift on letters).

Fills and white-out are made from the paths the hand actually drew for the routes (see
drawing_marks.py); in the one-line modes a fill's edges leave out the travel line that
leads into each route, so a band is bounded by its two routes only. A shadow with `follows = "<drawing>"` moves with that drawing's feet
as the style's proportions move them, so it stays under the feet in every style.

The background (`background.kind`) is drawn first, as its own group with id `background`
and kind `background`, inside the first frame's box (the canvas without a frame), or
inside `background.box` when the style sets one (clipped to that frame box).

`occlusion.skip_hidden_lines`: `true` puts each subject's white-out right under that
subject, so it hides whatever was drawn before it (hidden lines are not seen). `false` lays
all white-outs right after the background instead: subjects still hide the background, but
lines of overlapping subjects show through each other.

A `tone` subject is a zone outlined by hand: the hand runs along its outline (see
`drawing_marks.zone_edge`) and its fill is clipped to that path; the outline
is inked (thin, `TONE_OUTLINE_WIDTH`) only with `outline = true`, and only then is it part
of the one line.

`SubjectInk.lines` (SVG `data-lines`) counts the pen-down ink strokes of a subject's line
work: its contour routes, frame, bubble outline, shadow and an inked tone outline. White
strokes (white-out, shine), white and spot routes, fills (tone zones included) and the
lettering inside a bubble are not counted. A text subject has only lettering, so it counts
its letter strokes. With `one_line_per_subject` every frame, bubble, drawing and shadow has
`lines = 1`; with `one_line` every subject that puts ink on the line has `lines = 1`; a
tone zone without an outline has 0.
"""

import dataclasses
import random
from collections.abc import Sequence
from dataclasses import dataclass

from .background import background_marks
from .base_types import InkPath, Landmark, Point, SubjectInk
from .drawing_marks import (
    continued_routes,
    drawing_cover,
    drawing_fills,
    follow_drawing,
    region_marks,
    joined,
    joined_details,
    route_strokes,
    zone_edge,
    zone_paths,
)
from .figure import with_figures
from .fills import SHADOW_ROW_FACTOR, row_offsets, shadow_marks, shadow_route, whiteout
from .hand import hand_path, hand_pieces, hand_walk
from .ink import ink_line, ink_segments
from .lettering import letter_marks, letter_route, letter_strokes, text_in_box
from .outlines import bubble_route, frame_route, frame_sides
from .proportions import transform_routes
from .style_types import route_color, white_color
from .scene import RESERVED_ID, canvas_size, draw_order, frame_box
from .region_fills import outline_halves
from .scene_types import Bubble, Drawing, Frame, Route, Scene, Shadow, Subject, Text, ToneZone
from .style_types import Style

BACKGROUND_ID = RESERVED_ID

FRAME_WIDTH = 0.9  # × nib.base_width, one lap (oneline2: 3.0 against 3.6 for the dog)
FRAME_SIDE_WIDTH = 1.05  # × nib.base_width, four sides (brushonly: 3.6 against 3.4)
# Both are the defaults of `weights.frame`; the bubble and tone outline weights are style keys.
FRAME_SIDE_NOISE = 0.2  # × line.curvature_noise: long, nearly straight strokes
FRAME_SIDE_ERROR = 0.5  # × line.landmark_error
FRAME_SIDE_OVERSHOOT = (0.0, 4.0)
FRAME_SIDE_TAPER = (0.04, 0.06)
BUBBLE_WHITEOUT_INSET = 1.0
LETTER_TRAVEL_WEIGHT = 0.22  # one_line: the hand barely touches the paper between letter strokes
TEXT_WHITEOUT_PAD = 0.3  # × letter height around a text block


@dataclass(frozen=True)
class Drawn:
    """A subject's ink before it is placed: its white-out, then everything else."""

    whiteout: list[InkPath]
    ink: list[InkPath]
    lines: int


def compose_scene(scene: Scene, style: Style, seed: int) -> tuple[SubjectInk, ...]:
    """Ink for the background and every subject, in draw order (later is on top)."""
    scene = with_figures(scene, style)
    canvas = canvas_size(scene, style)
    shaped = tuple(with_proportions(s, style, seed) for s in scene.subjects)
    placed = tuple(follow_drawing(s, scene.subjects, shaped) for s in shaped)
    ordered = draw_order(placed, style)
    if style.continuity.mode == "one_line":
        drawn = compose_one_line(ordered, style, seed, canvas)
    else:
        drawn = [compose_subject(s, style, subject_rng(seed, s.id), canvas) for s in ordered]

    background = compose_background(scene.subjects, style, seed, canvas)
    skip_hidden = style.occlusion.skip_hidden_lines
    if not skip_hidden:
        background += [path for d in drawn for path in d.whiteout]
    result = []
    if background:
        result.append(SubjectInk(BACKGROUND_ID, BACKGROUND_ID, tuple(background), 0))
    for subject, d in zip(ordered, drawn):
        paths = (d.whiteout if skip_hidden else []) + d.ink
        result.append(SubjectInk(subject.id, subject.kind, tuple(paths), d.lines))
    return tuple(result)


def subject_rng(seed: int, subject_id: str) -> random.Random:
    return random.Random(f"{seed}:{subject_id}")


def with_proportions(subject: Subject, style: Style, seed: int) -> Subject:
    """A drawing with the style's proportions applied to its routes, once, before anything
    is drawn from them. The warp has its own RNG key, so it doesn't shift the hand's."""
    if not isinstance(subject, Drawing):
        return subject
    routes = transform_routes(subject.routes, style.proportions, f"{seed}:{subject.id}:warp")
    return dataclasses.replace(subject, routes=routes)


def frame_weight(style: Style, one_lap: bool) -> float:
    if style.weights.frame is not None:
        return style.weights.frame
    return FRAME_WIDTH if one_lap else FRAME_SIDE_WIDTH


def compose_background(
    subjects: Sequence[Subject], style: Style, seed: int, canvas: tuple[int, int]
) -> list[InkPath]:
    """Background marks inside the first frame (or the whole canvas), limited to
    `background.box` when the style sets one."""
    frames = [s for s in subjects if isinstance(s, Frame)]
    box = frame_box(frames[0], canvas) if frames else (0.0, 0.0, float(canvas[0]), float(canvas[1]))
    limit = style.background.box
    if limit is not None:
        box = (max(box[0], limit[0]), max(box[1], limit[1]), min(box[2], limit[2]), min(box[3], limit[3]))
        if box[0] >= box[2] or box[1] >= box[3]:
            return []
    rng = random.Random(f"{seed}:<background>")
    return background_marks(box, style.background, style.nib, style.pressure, style.palette.ink, style.line, rng)


def compose_subject(subject: Subject, style: Style, rng: random.Random, canvas: tuple[int, int]) -> Drawn:
    """A subject drawn with `free` or `one_line_per_subject` continuity."""
    if isinstance(subject, Frame):
        return draw_frame(subject, style, rng, canvas)
    if isinstance(subject, Bubble):
        return draw_bubble(subject, style, rng)
    if isinstance(subject, Text):
        return draw_text(subject, style, rng)
    if isinstance(subject, Drawing):
        return draw_drawing(subject, style, rng)
    if isinstance(subject, Shadow):
        return draw_shadow(subject, style, rng)
    if isinstance(subject, ToneZone):
        return draw_tone(subject, style, rng)
    raise TypeError(f"unknown subject {subject!r}")


# ---------------------------------------------------------------- one subject at a time


def draw_frame(frame: Frame, style: Style, rng: random.Random, canvas: tuple[int, int]) -> Drawn:
    box = frame_box(frame, canvas)
    ink_color = style.palette.ink
    if style.continuity.mode != "free":
        points = hand_path(frame_route(box, rng), style.line, rng)
        width = style.nib.base_width * frame_weight(style, one_lap=True)
        return Drawn([], ink_line(points, style.nib, style.pressure, ink_color, rng, width=width), 1)
    tweaks = dict(
        noise=style.line.curvature_noise * FRAME_SIDE_NOISE,
        landmark_error=style.line.landmark_error * FRAME_SIDE_ERROR,
        overshoot=FRAME_SIDE_OVERSHOOT,
    )
    sides = frame_sides(box)
    ink: list[InkPath] = []
    for side in sides:
        points = hand_path(side, style.line, rng, **tweaks)
        ink += ink_line(
            points, style.nib, style.pressure, ink_color, rng,
            width=style.nib.base_width * frame_weight(style, one_lap=False), end_taper=FRAME_SIDE_TAPER,
        )
    return Drawn([], ink, len(sides))


def draw_bubble(bubble: Bubble, style: Style, rng: random.Random) -> Drawn:
    points = hand_path(bubble_route(bubble, rng), style.line, rng)
    cover = bubble_cover(points, style, rng)
    width = style.nib.base_width * style.weights.bubble
    outline = ink_line(points, style.nib, style.pressure, style.palette.ink, rng, width=width)
    anchor, height = text_in_box(bubble.text, bubble.box, style.lettering)
    letters, _ = letter_marks(
        bubble.text, anchor, style.lettering, style.nib, style.pressure, style.palette.ink, style.line, rng,
        size=height,
    )
    return Drawn(cover, outline + letters, 1)


def bubble_cover(outline: Sequence[Point], style: Style, rng: random.Random) -> list[InkPath]:
    return whiteout([outline], style.occlusion, white_color(style.palette), style.line, rng, inset=BUBBLE_WHITEOUT_INSET)


def draw_text(text: Text, style: Style, rng: random.Random) -> Drawn:
    cover = text_cover(text, style, rng)
    letters, strokes = letter_marks(
        text.text, text.at, style.lettering, style.nib, style.pressure, style.palette.ink, style.line, rng,
        size=text.size, align=text.align,
    )
    return Drawn(cover, letters, strokes)


def text_cover(text: Text, style: Style, rng: random.Random) -> list[InkPath]:
    """White rows over the text block plus a margin, so free lettering stays legible."""
    if style.occlusion.mode != "whiteout":
        return []
    route = letter_route(text.text, text.at, style.lettering, size=text.size, align=text.align)
    height = style.lettering.height if text.size is None else text.size
    pad = height * TEXT_WHITEOUT_PAD
    x0, x1 = min(m.x for m in route) - pad, max(m.x for m in route) + pad
    y0, y1 = min(m.y for m in route) - pad, max(m.y for m in route) + pad
    sides = [vertical_line(x0, y0, y1), vertical_line(x1, y0, y1)]
    return whiteout(sides, style.occlusion, white_color(style.palette), style.line, rng, inset=0.0)


def vertical_line(x: float, y0: float, y1: float) -> list[Point]:
    count = max(2, int((y1 - y0) / 2) + 1)
    return [(x, y0 + (y1 - y0) * k / (count - 1)) for k in range(count)]


def draw_drawing(drawing: Drawing, style: Style, rng: random.Random) -> Drawn:
    routes = drawing.routes
    drawn = [route for route in routes if in_line_work(route)]
    nib, pressure, color = style.nib, style.pressure, style.palette.ink
    ink: list[InkPath] = []
    if style.continuity.mode == "free":
        route_paths = []
        lines = 0
        for route in drawn:
            stroke_marks = route_strokes(route, free=True)
            walks = [hand_walk(marks, style.line, rng) for marks in stroke_marks]
            strokes = [points for points, _ in walks]
            for marks, (points, heading_for) in zip(stroke_marks, walks):
                details = [marks[k].detail for k in heading_for]
                ink += ink_line(points, nib, pressure, color, rng, width=route.width, details=details)
            route_paths.append(joined(strokes))
            lines += len(strokes)
        fill_paths = list(route_paths)
    else:
        route_marks = continued_routes(drawn)
        route_paths, arrivals, details = hand_pieces(route_marks, style.line, rng)
        ink = ink_line(joined(route_paths), nib, pressure, color, rng, details=joined_details(route_paths, details))
        lines = 1 if ink else 0
        fill_paths = [
            path[arrival:] if len(marks) == len(route.points) else path
            for path, arrival, marks, route in zip(route_paths, arrivals, route_marks, drawn)
        ]
    edges = {route.id: path for route, path in zip(drawn, fill_paths)}
    edges.update(zone_paths(routes, style.line, rng))
    overlay_paths, overlay_ink = overlay_strokes(routes, style, rng)
    edges.update(overlay_paths)
    cover = drawing_cover(drawing, route_paths, edges, style, rng)
    fills = drawing_fills(drawing, edges, style, rng)
    return Drawn(cover, fills + ink + overlay_ink, lines)


def in_line_work(route: Route) -> bool:
    """Inked in the ink colour: part of the line work (and of the one line)."""
    return route.draw and route.ink == "black"


def overlay_strokes(
    routes: Sequence[Route], style: Style, rng: random.Random
) -> tuple[dict[str, list[Point]], list[InkPath]]:
    """Routes with `ink = "white"` or `"spot"`: each its own hand stroke in that colour, laid
    over the drawing's fills and lines (light cut into a black, a pink curl, blush). They are
    never part of a one line and are not counted in `lines`. Returns (paths by route id,
    ink)."""
    paths: dict[str, list[Point]] = {}
    ink: list[InkPath] = []
    for route in routes:
        if not route.draw or route.ink == "black":
            continue
        points, heading_for = hand_walk(list(route.points), style.line, rng)
        details = [route.points[k].detail for k in heading_for]
        paths[route.id] = points
        ink += ink_line(
            points, style.nib, style.pressure, route_color(route.ink, style.palette), rng,
            width=route.width, details=details,
        )
    return paths, ink


def draw_tone(tone: ToneZone, style: Style, rng: random.Random) -> Drawn:
    """A hand-outlined zone of one of the region fills; the outline is inked only on request."""
    edge = zone_edge(tone.points, style.line, rng)
    marks = tone_marks(tone, edge, style, rng)
    if not tone.outline:
        return Drawn([], marks, 0)
    width = style.nib.base_width * style.weights.tone_outline
    outline = ink_line(edge, style.nib, style.pressure, style.palette.ink, rng, width=width)
    return Drawn([], marks + outline, 1)


def tone_marks(tone: ToneZone, edge: list[Point], style: Style, rng: random.Random) -> list[InkPath]:
    a, b = outline_halves(edge)
    return region_marks(tone.pattern, tone, a, b, style, rng)


def draw_shadow(shadow: Shadow, style: Style, rng: random.Random) -> Drawn:
    one_line = style.continuity.mode != "free"
    ink = shadow_marks(
        shadow.points, shadow.width, style.fills, style.nib, style.pressure, style.palette.ink, style.line, rng,
        one_line=one_line,
    )
    if not ink:
        return Drawn([], [], 0)
    if style.fills.shadow == "zigzag" or one_line:
        return Drawn([], ink, 1)
    return Drawn([], ink, len(row_offsets(shadow.width, style.fills.scribble_spacing * SHADOW_ROW_FACTOR)))


# ---------------------------------------------------------------- one line for everything


@dataclass(frozen=True)
class Leg:
    """A stretch of the one line: landmarks, and the ink width there (× nib.base_width)."""

    marks: list[Landmark]
    weight: float = 1.0
    travel: bool = False  # travel between parts: ink, but not part of the silhouette
    own_start: bool = False  # starts at its route's first landmark: what comes before is travel
    steady: bool = False  # written with an even touch: no pressure swells (letters)


def compose_one_line(
    subjects: Sequence[Subject], style: Style, seed: int, canvas: tuple[int, int]
) -> list[Drawn]:
    """`continuity.mode = "one_line"`: one pen line through all subjects in draw order.

    The line uses the RNG `"{seed}:one_line"`; white-out and solid blacks use each
    subject's own RNG. Each subject gets its piece of the line (the travel to it included).
    """
    rngs = [subject_rng(seed, s.id) for s in subjects]
    plans = [with_travel(one_line_legs(s, style, rng, canvas)) for s, rng in zip(subjects, rngs)]
    legs = [leg for plan in plans for leg in plan]
    line_rng = random.Random(f"{seed}:one_line")
    pieces, arrivals, details = hand_pieces([leg.marks for leg in legs], style.line, line_rng)
    inks = ink_segments(
        pieces, style.nib, style.pressure, style.palette.ink, line_rng,
        weights=[leg.weight for leg in legs], steady=[leg.steady for leg in legs], details=details,
    )
    drawn = []
    for subject, rng, plan in zip(subjects, rngs, plans):
        own_pieces, pieces = pieces[: len(plan)], pieces[len(plan):]
        own_inks, inks = inks[: len(plan)], inks[len(plan):]
        own_arrivals, arrivals = arrivals[: len(plan)], arrivals[len(plan):]
        shape = [piece for piece, leg in zip(own_pieces, plan) if not leg.travel]
        edges = [
            piece[arrival:] if leg.own_start else piece
            for piece, arrival, leg in zip(own_pieces, own_arrivals, plan)
            if not leg.travel
        ]
        cover, blacks, on_top = one_line_extras(subject, shape, edges, style, rng)
        ink = [path for leg_ink in own_inks for path in leg_ink]
        drawn.append(Drawn(cover, blacks + ink + on_top, 1 if ink else 0))
    return drawn


def with_travel(legs: list[Leg]) -> list[Leg]:
    """The legs with the first landmark split off as a travel leg of its own: the line
    drawn towards it comes from the previous subject."""
    if not legs or not legs[0].marks:
        return [Leg([], travel=True), *legs]
    first = legs[0]
    return [Leg(first.marks[:1], travel=True), Leg(first.marks[1:], first.weight, steady=first.steady), *legs[1:]]


def one_line_legs(subject: Subject, style: Style, rng: random.Random, canvas: tuple[int, int]) -> list[Leg]:
    """A subject's piece of the one line, in order. For a drawing, one leg per route."""
    if isinstance(subject, Frame):
        return [Leg(frame_route(frame_box(subject, canvas), rng), frame_weight(style, one_lap=True))]
    if isinstance(subject, Bubble):
        anchor, height = text_in_box(subject.text, subject.box, style.lettering)
        strokes = letter_strokes(subject.text, anchor, style.lettering, size=height)
        return [Leg(bubble_route(subject, rng), style.weights.bubble), *lettering_legs(strokes, style)]
    if isinstance(subject, Text):
        strokes = letter_strokes(subject.text, subject.at, style.lettering, size=subject.size, align=subject.align)
        return lettering_legs(strokes, style, lead_in=False)  # the line arrives from the previous subject
    if isinstance(subject, Drawing):
        routes = [route for route in subject.routes if in_line_work(route)]
        marks = continued_routes(routes)
        return [Leg(m, own_start=len(m) == len(route.points)) for m, route in zip(marks, routes)]
    if isinstance(subject, Shadow):
        return [Leg(shadow_route(subject.points, subject.width, style.fills, rng))]
    if isinstance(subject, ToneZone):
        if not subject.outline:
            return []
        closed = [*subject.points, subject.points[0]]
        return [Leg(closed, style.weights.tone_outline)]
    raise TypeError(f"unknown subject {subject!r}")


def lettering_legs(strokes: list[list[Landmark]], style: Style, *, lead_in: bool = True) -> list[Leg]:
    """Glyph strokes at the lettering width, each reached by a light travel leg (except the
    first one when `lead_in` is false)."""
    weight = style.lettering.width / style.nib.base_width
    legs = []
    for k, stroke in enumerate(strokes):
        if k == 0 and not lead_in:
            legs.append(Leg(stroke, weight, steady=True))
            continue
        legs.append(Leg(stroke[:1], LETTER_TRAVEL_WEIGHT, travel=True, steady=True))
        legs.append(Leg(stroke[1:], weight, steady=True))
    return legs


def one_line_extras(
    subject: Subject, shape: list[list[Point]], edges: list[list[Point]], style: Style, rng: random.Random
) -> tuple[list[InkPath], list[InkPath], list[InkPath]]:
    """(white-out, fills, white and spot strokes on top) of a subject. White-out follows the paths of
    its legs (travel legs left out); fills use `edges`, the same paths without the travel
    into each route."""
    if isinstance(subject, Bubble):
        return bubble_cover(shape[0], style, rng), [], []
    if isinstance(subject, Text):
        return text_cover(subject, style, rng), [], []
    if isinstance(subject, Drawing):
        routes = subject.routes
        by_id = {route.id: edge for route, edge in zip([r for r in routes if in_line_work(r)], edges)}
        by_id.update(zone_paths(routes, style.line, rng))
        overlay_paths, overlay_ink = overlay_strokes(routes, style, rng)
        by_id.update(overlay_paths)
        cover = drawing_cover(subject, shape, by_id, style, rng)
        return cover, drawing_fills(subject, by_id, style, rng), overlay_ink
    if isinstance(subject, ToneZone):
        edge = shape[0] if subject.outline and shape else zone_edge(subject.points, style.line, rng)
        return [], tone_marks(subject, edge, style, rng), []
    return [], [], []
