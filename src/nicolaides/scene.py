"""Load and validate scenes; resolve what depends on the style (canvas, frame, draw order).

The format is documented in src/nicolaides/docs/scene-format.md.
"""

import difflib
import tomllib
from importlib import resources
from pathlib import Path
from typing import Any

from .errors import SceneError, StyleError
from .scene_subjects import SUBJECT_PARSERS, check_unique
from .scene_types import Box, Drawing, Figure, Frame, Scene, Shadow, Subject
from .placement import place_subject
from .scene_values import as_choice, as_int, as_list, as_point, as_positive, as_string, as_table, check_keys
from .style import apply_overrides, flatten_overrides
from .style_types import SCENE_KINDS, Style

HEADER_KEYS = ("style", "seed", "canvas", "overrides", "subjects")
PLACEMENT_KEYS = ("offset", "scale")  # every subject kind takes them (placement.py)
# A figure is a kind in the scene only: it becomes a drawing before anything is drawn, so
# styles order and overlap it as a drawing and never name it in `subjects_order`.
SUBJECT_KINDS = (*SCENE_KINDS, "figure")
RESERVED_ID = "background"  # the SVG group of the style's background marks
FRAME_MARGIN = 42.0  # px between the canvas edge and a frame without a box


def load_scene(path: str | Path) -> Scene:
    """Read and validate a scene file."""
    file = Path(path)
    if not file.is_file():
        raise SceneError(f"scene file not found: {path}")
    return parse_scene(file.read_text(encoding="utf-8"), str(file))


def parse_scene(toml_text: str, source: str = "<scene>") -> Scene:
    """A validated Scene from TOML text (the MCP server passes text, the CLI a file)."""
    try:
        data = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise SceneError(f"{source}: not valid TOML: {exc}") from exc
    try:
        return scene_from_table(data)
    except SceneError as exc:
        raise SceneError(f"{source}: {exc}") from exc


def scene_from_table(data: dict[str, Any]) -> Scene:
    check_keys(data, HEADER_KEYS, ("subjects",), "scene")
    style = as_string(data["style"], "style") if "style" in data else None
    seed = as_int(data.get("seed", 0), "seed")
    canvas = parse_canvas(data["canvas"]) if "canvas" in data else None
    overrides = parse_overrides(data.get("overrides", {}))
    raw_subjects = as_list(data["subjects"], "subjects")
    if not raw_subjects:
        raise SceneError("subjects: a scene needs at least one subject")
    subjects = tuple(parse_subject(raw, i) for i, raw in enumerate(raw_subjects))
    check_unique([s.id for s in subjects], "subjects")
    check_follows(subjects)
    return Scene(subjects=subjects, style=style, seed=seed, canvas=canvas, overrides=overrides)


def check_follows(subjects: tuple[Subject, ...]) -> None:
    """A shadow's `follows` must name a drawing or a figure of the scene."""
    drawings = [s.id for s in subjects if isinstance(s, (Drawing, Figure))]
    for subject in subjects:
        if isinstance(subject, Shadow) and subject.follows is not None and subject.follows not in drawings:
            hint = difflib.get_close_matches(subject.follows, drawings, n=1)
            suggestion = f'; did you mean "{hint[0]}"?' if hint else f"; drawings: {', '.join(drawings) or 'none'}"
            raise SceneError(f'subjects "{subject.id}".follows: no drawing "{subject.follows}"{suggestion}')


def parse_canvas(value: Any) -> tuple[int, int] | None:
    table = as_table(value, "canvas")
    check_keys(table, ("size",), (), "canvas")
    if "size" not in table:
        return None
    size = as_list(table["size"], "canvas.size")
    if len(size) != 2:
        raise SceneError(f"canvas.size: expected [width, height], got {len(size)} items")
    width = as_int(size[0], "canvas.size[0]")
    height = as_int(size[1], "canvas.size[1]")
    if width <= 0 or height <= 0:
        raise SceneError(f"canvas.size: width and height must be positive, got {size}")
    return (width, height)


def parse_overrides(value: Any) -> dict[str, Any]:
    """Dotted style keys, checked against the style schema (independent of which style)."""
    overrides = flatten_overrides(as_table(value, "overrides"))
    try:
        apply_overrides(Style(), overrides)
    except StyleError as exc:
        raise SceneError(f"overrides: {exc}") from exc
    return overrides


def parse_subject(value: Any, index: int) -> Subject:
    path = f"subjects[{index}]"
    table = as_table(value, path)
    for key in ("id", "kind"):
        if key not in table:
            raise SceneError(f'{path}: missing required key "{key}"')
    subject_id = as_string(table["id"], f"{path}.id")
    if not subject_id:
        raise SceneError(f"{path}.id: must not be empty")
    if subject_id == RESERVED_ID:
        raise SceneError(f'{path}.id: "{RESERVED_ID}" is reserved for the style\'s background; pick another id')
    path = f'{path} "{subject_id}"'
    kind = as_choice(table["kind"], SUBJECT_KINDS, f"{path}.kind")
    offset = as_point(table["offset"], f"{path}.offset") if "offset" in table else (0.0, 0.0)
    scale = as_positive(table["scale"], f"{path}.scale") if "scale" in table else 1.0
    own_keys = {key: value for key, value in table.items() if key not in PLACEMENT_KEYS}
    return place_subject(SUBJECT_PARSERS[kind](own_keys, path), offset, scale)


def canvas_size(scene: Scene, style: Style) -> tuple[int, int]:
    """The landmark coordinate space: scene [canvas].size, else the style's output.size."""
    return scene.canvas if scene.canvas is not None else style.output.size


def frame_box(frame: Frame, canvas: tuple[int, int]) -> Box:
    """The frame's box, or the canvas inset by FRAME_MARGIN when the scene gave none."""
    if frame.box is not None:
        return frame.box
    width, height = canvas
    return (FRAME_MARGIN, FRAME_MARGIN, width - FRAME_MARGIN, height - FRAME_MARGIN)


def draw_order(subjects: tuple[Subject, ...], style: Style) -> tuple[Subject, ...]:
    """Subjects sorted by continuity.subjects_order (file order within a kind).

    Kinds missing from the list come last, in file order. No list = plain file order.
    Draw order is also overlap order: later is on top.
    """
    order = style.continuity.subjects_order
    if order is None:
        return subjects
    rank = {kind: i for i, kind in enumerate(order)}
    indexed = list(enumerate(subjects))
    indexed.sort(key=lambda pair: (rank.get(pair[1].kind, len(order)), pair[0]))
    return tuple(subject for _, subject in indexed)


def scene_format_doc() -> str:
    """The scene format reference (docs/scene-format.md shipped inside the package)."""
    return resources.files("nicolaides").joinpath("docs/scene-format.md").read_text("utf-8")
