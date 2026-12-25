"""Load, validate and override styles.

A style is a TOML file whose sections match the dataclasses in `style_types.py`.
Built-in styles ship in `nicolaides/styles/`; `load_style` also accepts a path.
"""

import dataclasses
import tomllib
from importlib import resources
from pathlib import Path
from typing import Any

from .errors import StyleError, did_you_mean
from .schema import build_dataclass
from .style_types import Style

BUILTIN_PACKAGE = "nicolaides.styles"


def parse_style(toml_text: str, source: str = "<style>") -> Style:
    """A validated Style from TOML text. Missing keys get their defaults."""
    try:
        data = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as exc:
        raise StyleError(f"{source}: not valid TOML: {exc}") from exc
    try:
        return checked(build_dataclass(Style, data, "", StyleError))
    except StyleError as exc:
        raise StyleError(f"{source}: {exc}") from exc


def load_style(name_or_path: str) -> Style:
    """A built-in style by id (e.g. "brush-manga") or a style read from a .toml path."""
    path = Path(name_or_path)
    if name_or_path.endswith(".toml") or path.is_file():
        if not path.is_file():
            raise StyleError(f"style file not found: {name_or_path}")
        style = parse_style(path.read_text(encoding="utf-8"), str(path))
        return with_default_id(style, path.stem)
    builtin = builtin_style_ids()
    if name_or_path not in builtin:
        listed = ", ".join(builtin)
        hint = did_you_mean(name_or_path, builtin)
        raise StyleError(f'unknown style "{name_or_path}"{hint}; built-in styles: {listed}')
    text = resources.files(BUILTIN_PACKAGE).joinpath(f"{name_or_path}.toml").read_text("utf-8")
    style = parse_style(text, f"{name_or_path}.toml")
    return with_default_id(style, name_or_path)


def style_source(name_or_path: str) -> str:
    """The TOML text of a built-in style or a style file (validated by loading it first)."""
    load_style(name_or_path)
    path = Path(name_or_path)
    if name_or_path.endswith(".toml") or path.is_file():
        return path.read_text(encoding="utf-8")
    return resources.files(BUILTIN_PACKAGE).joinpath(f"{name_or_path}.toml").read_text("utf-8")


def with_default_id(style: Style, fallback_id: str) -> Style:
    """The style with meta.id set to `fallback_id` when the file left it empty."""
    if style.meta.id:
        return style
    meta = dataclasses.replace(style.meta, id=fallback_id)
    return dataclasses.replace(style, meta=meta)


def builtin_style_ids() -> list[str]:
    """Ids of the styles shipped with the package, sorted."""
    files = resources.files(BUILTIN_PACKAGE).iterdir()
    return sorted(f.name.removesuffix(".toml") for f in files if f.name.endswith(".toml"))


def list_builtin_styles() -> list[tuple[str, str, str]]:
    """(id, name, prompt description) for every built-in style."""
    result = []
    for style_id in builtin_style_ids():
        style = load_style(style_id)
        result.append((style.meta.id, style.meta.name, style.prompt.description.strip()))
    return result


def apply_overrides(style: Style, overrides: dict[str, Any]) -> Style:
    """A new Style with dotted-key overrides applied, e.g. {"line.blind.drift": 2.0}.

    Nested tables ({"line": {"step": 2}}) are accepted too. Every value is validated
    exactly like a style file; errors name the dotted path.
    """
    data = dataclasses.asdict(style)
    for dotted, value in flatten_overrides(overrides).items():
        data = set_dotted(data, dotted.split("."), value, dotted)
    try:
        return checked(build_dataclass(Style, data, "", StyleError))
    except StyleError as exc:
        raise StyleError(f"override: {exc}") from exc


POSITIVE_KEYS = ("hatching_gap", "hatching_width", "screentone_gap", "screentone_dot", "glitter_gap", "glitter_fleck")


def checked(style: Style) -> Style:
    """The style, after the checks the types alone can't express (sizes > 0, box order)."""
    for key in POSITIVE_KEYS:
        value = getattr(style.fills, key)
        if value <= 0:
            raise StyleError(f"fills.{key}: must be greater than 0, got {value}")
    if not style.palette.glitter:
        raise StyleError("palette.glitter: needs at least one colour (the coat, then its flecks)")
    box = style.background.box
    if box is not None and (box[0] >= box[2] or box[1] >= box[3]):
        raise StyleError(f"background.box: expected [x0, y0, x1, y1] with x0 < x1 and y0 < y1, got {list(box)}")
    return style


def flatten_overrides(overrides: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """{"line": {"blind": {"drift": 2}}} -> {"line.blind.drift": 2}; dotted keys pass through."""
    flat: dict[str, Any] = {}
    for key, value in overrides.items():
        dotted = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flat.update(flatten_overrides(value, dotted))
        else:
            flat[dotted] = value
    return flat


def set_dotted(
    data: dict[str, Any], keys: list[str], value: Any, dotted: str
) -> dict[str, Any]:
    """A copy of nested dict `data` with `value` stored under `keys` (missing tables created)."""
    head, rest = keys[0], keys[1:]
    if not rest:
        return {**data, head: value}
    child = data.get(head, {})
    if not isinstance(child, dict):
        raise StyleError(f'override: "{dotted}": "{head}" is a value, not a section')
    return {**data, head: set_dotted(child, rest, value, dotted)}


def style_prompt_text(style: Style) -> str:
    """The [prompt] section as readable text for an agent composing a scene."""
    lines = [f"Style: {style.meta.name or style.meta.id} ({style.meta.id})", ""]
    lines.append(style.prompt.description.strip())
    if style.prompt.do:
        lines += ["", "Do:"] + [f"- {item}" for item in style.prompt.do]
    if style.prompt.dont:
        lines += ["", "Don't:"] + [f"- {item}" for item in style.prompt.dont]
    return "\n".join(lines) + "\n"
