"""Parse one `[[subjects]]` table of each kind into its dataclass."""

from collections.abc import Callable
from typing import Any

from .base_types import Landmark
from .errors import SceneError, did_you_mean
from .glyphs import supported_characters, unsupported_characters
from .route_helpers import SPIRAL_DETAIL, ZIGZAG_DETAIL, spiral, zigzag
from .scene_types import Bubble, Drawing, Fill, Frame, Route, Shadow, Subject, Text, ToneZone
from .scene_values import (
    as_bool,
    as_box,
    as_choice,
    as_detail,
    as_int,
    as_landmarks,
    as_list,
    as_number,
    as_point,
    as_positive,
    as_string,
    as_table,
    check_keys,
)
from .smooth_curve import smooth_landmarks

PARTS = ("head", "body", "limb", "eye")
INKS = ("black", "white")
ALIGNS = ("center", "left")
FILL_KINDS = ("scribble", "hatching", "screentone")
FILL_KEYS = {
    "scribble": ("kind", "between", "area"),
    "hatching": ("kind", "between", "area", "angle", "gap", "cross"),
    "screentone": ("kind", "between", "area", "angle", "gap", "dot", "fade"),
}
PATTERNS = ("screentone", "hatching")
TONE_KEYS = {
    "screentone": ("id", "kind", "points", "pattern", "outline", "angle", "gap", "dot", "fade"),
    "hatching": ("id", "kind", "points", "pattern", "outline", "angle", "gap", "cross"),
}


def parse_drawing(table: dict[str, Any], path: str) -> Drawing:
    check_keys(table, ("id", "kind", "routes", "fills", "cover"), ("routes",), path)
    raw_routes = as_list(table["routes"], f"{path}.routes")
    if not raw_routes:
        raise SceneError(f"{path}.routes: a drawing needs at least one route")
    routes = tuple(parse_route(r, f"{path}.routes[{i}]") for i, r in enumerate(raw_routes))
    route_ids = [route.id for route in routes]
    check_unique(route_ids, f"{path}.routes")
    raw_fills = as_list(table.get("fills", []), f"{path}.fills")
    fills = tuple(parse_fill(f, f"{path}.fills[{i}]", route_ids) for i, f in enumerate(raw_fills))
    cover = parse_cover(table["cover"], f"{path}.cover", route_ids) if "cover" in table else None
    return Drawing(id=table["id"], routes=routes, fills=fills, cover=cover)


def parse_cover(value: Any, path: str, route_ids: list[str]) -> tuple[str, ...]:
    """The ids of the routes whose inside hides what is behind the drawing."""
    return tuple(as_route_id(item, f"{path}[{i}]", route_ids) for i, item in enumerate(as_list(value, path)))


def parse_route(value: Any, path: str) -> Route:
    """A route with `points`, or one helper (`spiral` / `zigzag`) expanded to landmarks."""
    table = as_table(value, path)
    if "side" in table:
        raise SceneError(
            f"{path}.side: this key was removed. Styles no longer stretch the right side of a "
            "drawing; put the difference into the landmarks themselves"
        )
    check_keys(
        table, ("id", "points", "spiral", "zigzag", "part", "draw", "smooth", "ink", "width"), ("id",), path
    )
    route_id = as_string(table["id"], f"{path}.id")
    path = f'{path} "{route_id}"'
    sources = [key for key in ("points", "spiral", "zigzag") if key in table]
    if len(sources) != 1:
        raise SceneError(f"{path}: give exactly one of points, spiral, zigzag (got {sources or 'none'})")
    source = sources[0]
    if source == "points":
        points = as_landmarks(table["points"], f"{path}.points")
    elif source == "spiral":
        points = parse_spiral(table["spiral"], f"{path}.spiral")
    else:
        points = parse_zigzag(table["zigzag"], f"{path}.zigzag")
    if "smooth" in table and source != "points":
        raise SceneError(f"{path}.smooth: only a route with points can be smoothed, not a {source}")
    if as_bool(table.get("smooth", False), f"{path}.smooth"):
        points = smooth_landmarks(points)
    part = as_choice(table["part"], PARTS, f"{path}.part") if "part" in table else None
    draw = as_bool(table.get("draw", True), f"{path}.draw")
    ink = as_choice(table.get("ink", "black"), INKS, f"{path}.ink")
    width = as_positive(table["width"], f"{path}.width") if "width" in table else None
    return Route(id=route_id, points=points, part=part, draw=draw, ink=ink, width=width)


def parse_spiral(value: Any, path: str) -> tuple[Landmark, ...]:
    table = as_table(value, path)
    check_keys(table, ("center", "radius", "turns", "detail"), ("center", "radius"), path)
    return spiral(
        center=as_point(table["center"], f"{path}.center"),
        radius=as_positive(table["radius"], f"{path}.radius"),
        turns=as_positive(table.get("turns", 3.5), f"{path}.turns"),
        detail=as_detail(table.get("detail", SPIRAL_DETAIL), f"{path}.detail"),
    )


def parse_zigzag(value: Any, path: str) -> tuple[Landmark, ...]:
    table = as_table(value, path)
    check_keys(table, ("from", "to", "width", "count", "detail"), ("from", "to", "width", "count"), path)
    count = as_int(table["count"], f"{path}.count")
    if count < 1:
        raise SceneError(f"{path}.count: must be at least 1, got {count}")
    return zigzag(
        start=as_point(table["from"], f"{path}.from"),
        end=as_point(table["to"], f"{path}.to"),
        width=as_positive(table["width"], f"{path}.width"),
        count=count,
        detail=as_detail(table.get("detail", ZIGZAG_DETAIL), f"{path}.detail"),
    )


def parse_fill(value: Any, path: str, route_ids: list[str]) -> Fill:
    """`between = [a, b]` (the band between two routes) or `area = "zone"` (a closed route)."""
    table = as_table(value, path)
    kind = as_choice(table.get("kind", "scribble"), FILL_KINDS, f"{path}.kind")
    check_keys(table, FILL_KEYS[kind], (), f"{path} ({kind})")
    sources = [key for key in ("between", "area") if key in table]
    if len(sources) != 1:
        raise SceneError(f"{path}: give exactly one of between = [route_a, route_b] or area = route (got {sources or 'none'})")
    between = None
    area = None
    if "between" in table:
        items = as_list(table["between"], f"{path}.between")
        if len(items) != 2:
            raise SceneError(f"{path}.between: expected two route ids, got {len(items)} items")
        names = tuple(as_route_id(b, f"{path}.between[{i}]", route_ids) for i, b in enumerate(items))
        between = (names[0], names[1])
    else:
        area = as_route_id(table["area"], f"{path}.area", route_ids)
    return Fill(
        between=between,
        area=area,
        kind=kind,
        **pattern_values(table, path),
    )


def pattern_values(table: dict[str, Any], path: str) -> dict[str, Any]:
    """The optional hatching / screentone values of a fill or a tone zone."""
    return dict(
        angle=as_number(table["angle"], f"{path}.angle") if "angle" in table else None,
        gap=as_positive(table["gap"], f"{path}.gap") if "gap" in table else None,
        cross=as_bool(table.get("cross", False), f"{path}.cross"),
        dot=as_positive(table["dot"], f"{path}.dot") if "dot" in table else None,
        fade=as_bool(table.get("fade", False), f"{path}.fade"),
    )


def as_route_id(value: Any, path: str, route_ids: list[str]) -> str:
    name = as_string(value, path)
    if name not in route_ids:
        hint = did_you_mean(name, route_ids)
        raise SceneError(f'{path}: no route "{name}" in this drawing{hint}; routes: {", ".join(route_ids)}')
    return name


def parse_tone(table: dict[str, Any], path: str) -> ToneZone:
    pattern = as_choice(table.get("pattern", "screentone"), PATTERNS, f"{path}.pattern")
    check_keys(table, TONE_KEYS[pattern], ("points",), f"{path} ({pattern})")
    return ToneZone(
        id=table["id"],
        points=as_landmarks(table["points"], f"{path}.points", minimum=3),
        pattern=pattern,
        outline=as_bool(table.get("outline", False), f"{path}.outline"),
        **pattern_values(table, path),
    )


def parse_frame(table: dict[str, Any], path: str) -> Frame:
    check_keys(table, ("id", "kind", "box"), (), path)
    box = as_box(table["box"], f"{path}.box") if "box" in table else None
    return Frame(id=table["id"], box=box)


def parse_bubble(table: dict[str, Any], path: str) -> Bubble:
    check_keys(table, ("id", "kind", "box", "tail", "text"), ("box", "tail", "text"), path)
    return Bubble(
        id=table["id"],
        box=as_box(table["box"], f"{path}.box"),
        tail=as_point(table["tail"], f"{path}.tail"),
        text=as_lettering(table["text"], f"{path}.text"),
    )


def parse_text(table: dict[str, Any], path: str) -> Text:
    check_keys(table, ("id", "kind", "text", "at", "size", "align"), ("text", "at"), path)
    size = as_positive(table["size"], f"{path}.size") if "size" in table else None
    return Text(
        id=table["id"],
        text=as_lettering(table["text"], f"{path}.text"),
        at=as_point(table["at"], f"{path}.at"),
        size=size,
        align=as_choice(table.get("align", "center"), ALIGNS, f"{path}.align"),
    )


def parse_shadow(table: dict[str, Any], path: str) -> Shadow:
    check_keys(table, ("id", "kind", "points", "width", "follows"), ("points", "width"), path)
    follows = as_string(table["follows"], f"{path}.follows") if "follows" in table else None
    return Shadow(
        id=table["id"],
        points=as_landmarks(table["points"], f"{path}.points"),
        width=as_positive(table["width"], f"{path}.width"),
        follows=follows,
    )


def as_lettering(value: Any, path: str) -> str:
    """Text the single-stroke font can draw; names the first character it can't."""
    text = as_string(value, path)
    if not text.strip():
        raise SceneError(f"{path}: text is empty")
    missing = unsupported_characters(text)
    if missing:
        shown = ", ".join(f"{c!r} (U+{ord(c):04X})" for c in missing)
        raise SceneError(
            f"{path}: the lettering font has no glyph for {shown}; "
            f"supported: {supported_characters()} (lowercase is drawn as uppercase)"
        )
    return text


def check_unique(ids: list[str], path: str) -> None:
    seen: set[str] = set()
    for item in ids:
        if item in seen:
            raise SceneError(f'{path}: id "{item}" is used more than once')
        seen.add(item)


SUBJECT_PARSERS: dict[str, Callable[[dict[str, Any], str], Subject]] = {
    "drawing": parse_drawing,
    "frame": parse_frame,
    "bubble": parse_bubble,
    "text": parse_text,
    "shadow": parse_shadow,
    "tone": parse_tone,
}
