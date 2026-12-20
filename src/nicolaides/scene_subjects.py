"""Parse one `[[subjects]]` table of each kind into its dataclass."""

from collections.abc import Callable
from typing import Any

from .base_types import Landmark
from .errors import SceneError
from .glyphs import supported_characters, unsupported_characters
from .route_helpers import SPIRAL_DETAIL, ZIGZAG_DETAIL, spiral, zigzag
from .scene_types import Bubble, Drawing, Fill, Frame, Route, Shadow, Subject, Text
from .scene_values import (
    as_box,
    as_choice,
    as_detail,
    as_int,
    as_landmarks,
    as_list,
    as_point,
    as_positive,
    as_string,
    as_table,
    check_keys,
)

PARTS = ("head", "body", "limb", "eye")
SIDES = ("left", "right")
ALIGNS = ("center", "left")
FILL_KINDS = ("scribble",)


def parse_drawing(table: dict[str, Any], path: str) -> Drawing:
    check_keys(table, ("id", "kind", "routes", "fills"), ("routes",), path)
    raw_routes = as_list(table["routes"], f"{path}.routes")
    if not raw_routes:
        raise SceneError(f"{path}.routes: a drawing needs at least one route")
    routes = tuple(parse_route(r, f"{path}.routes[{i}]") for i, r in enumerate(raw_routes))
    route_ids = [route.id for route in routes]
    check_unique(route_ids, f"{path}.routes")
    raw_fills = as_list(table.get("fills", []), f"{path}.fills")
    fills = tuple(parse_fill(f, f"{path}.fills[{i}]", route_ids) for i, f in enumerate(raw_fills))
    return Drawing(id=table["id"], routes=routes, fills=fills)


def parse_route(value: Any, path: str) -> Route:
    """A route with `points`, or one helper (`spiral` / `zigzag`) expanded to landmarks."""
    table = as_table(value, path)
    check_keys(table, ("id", "points", "spiral", "zigzag", "part", "side"), ("id",), path)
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
    part = as_choice(table["part"], PARTS, f"{path}.part") if "part" in table else None
    side = as_choice(table["side"], SIDES, f"{path}.side") if "side" in table else None
    return Route(id=route_id, points=points, part=part, side=side)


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
    table = as_table(value, path)
    check_keys(table, ("kind", "between"), ("between",), path)
    kind = as_choice(table.get("kind", "scribble"), FILL_KINDS, f"{path}.kind")
    between = as_list(table["between"], f"{path}.between")
    if len(between) != 2:
        raise SceneError(f"{path}.between: expected two route ids, got {len(between)} items")
    names = tuple(as_string(b, f"{path}.between[{i}]") for i, b in enumerate(between))
    for name in names:
        if name not in route_ids:
            raise SceneError(f'{path}.between: no route "{name}" in this drawing; routes: {", ".join(route_ids)}')
    return Fill(between=(names[0], names[1]), kind=kind)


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
}
