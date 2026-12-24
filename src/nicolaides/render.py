"""The one entry point the CLI and the MCP server use: scene + style + seed -> SVG (+ PNG)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .base_types import SubjectInk
from .compose import compose_scene
from .errors import StyleError
from .lint import scene_warnings
from .png import PngBackendError, svg_to_png
from .scene import canvas_size
from .scene_types import Scene
from .style import apply_overrides, builtin_style_ids, load_style
from .style_types import Style
from .svg_document import svg_document


@dataclass(frozen=True)
class RenderResult:
    svg: str
    png: bytes | None  # None when "png" is not in output.formats or no renderer is available
    size: tuple[int, int]  # canvas size in px (SVG units); the PNG is size x png_scale
    style_id: str
    seed: int
    subjects: tuple[SubjectInk, ...]  # in draw order
    style: Style  # the style actually used, overrides applied
    png_scale: float
    png_error: str | None = None  # why png is None although "png" was asked for
    warnings: tuple[str, ...] = ()  # what will not draw well in this style (lint.py)


def render(
    scene: Scene,
    *,
    style: str | Style | None = None,
    seed: int | None = None,
    overrides: dict[str, Any] | None = None,
    png_scale: float | None = None,
    chrome_bin: str | None = None,
) -> RenderResult:
    """Render a scene.

    Style: the `style` argument, else the scene's `style`, else an error. Seed: the `seed`
    argument, else the scene's. Overrides: the scene's `[overrides]`, then `overrides` on top.
    PNG only when the style's `output.formats` has "png"; `png_scale` defaults to `output.scale`.
    A missing PNG renderer is not raised: `png` is None and `png_error` says why.
    `chrome_bin` is passed to the Playwright PNG backend (see png.py).
    """
    used_style = resolve_style(scene, style, overrides)
    used_seed = scene.seed if seed is None else seed
    size = canvas_size(scene, used_style)
    subjects = compose_scene(scene, used_style, used_seed)
    svg = svg_document(subjects, size, used_style)
    scale = used_style.output.scale if png_scale is None else png_scale
    png: bytes | None = None
    png_error: str | None = None
    if "png" in used_style.output.formats:
        try:
            png = svg_to_png(svg, scale, chrome_bin=chrome_bin)
        except PngBackendError as exc:
            png_error = str(exc)
    return RenderResult(
        svg=svg,
        png=png,
        size=size,
        style_id=used_style.meta.id,
        seed=used_seed,
        subjects=subjects,
        style=used_style,
        png_scale=scale,
        png_error=png_error,
        warnings=tuple(scene_warnings(scene, used_style)),
    )


def resolve_style(
    scene: Scene, style: str | Style | None, overrides: dict[str, Any] | None
) -> Style:
    """The style to draw with: argument > scene, then scene overrides, then argument overrides."""
    chosen = style if style is not None else scene.style
    if chosen is None:
        listed = ", ".join(builtin_style_ids())
        raise StyleError(
            f"no style given: set style = \"...\" in the scene or pass one; built-in styles: {listed}"
        )
    base = chosen if isinstance(chosen, Style) else load_style(chosen)
    with_scene = apply_overrides(base, scene.overrides)
    return apply_overrides(with_scene, overrides or {})


def write_outputs(result: RenderResult, out_path: str | Path) -> list[Path]:
    """Write the PNG and/or SVG next to each other: out.png -> out.png + out.svg.

    The PNG is written when the result has one; the SVG when "svg" is in `output.formats`
    or `out_path` itself ends in .svg. Returns the written paths.
    """
    out = Path(out_path)
    if out.suffix.lower() not in (".png", ".svg"):
        out = out.with_name(out.name + ".png")
    out.parent.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    if result.png is not None:
        png_path = out.with_suffix(".png")
        png_path.write_bytes(result.png)
        written.append(png_path)
    if "svg" in result.style.output.formats or out.suffix.lower() == ".svg":
        svg_path = out.with_suffix(".svg")
        svg_path.write_text(result.svg, encoding="utf-8")
        written.append(svg_path)
    return written


def summary(result: RenderResult) -> str:
    """A few lines about a render: style, seed, sizes, and the pen lines per subject."""
    width, height = result.size
    head = f"style {result.style_id}, seed {result.seed}, canvas {width}x{height}"
    if result.png is not None:
        png_w, png_h = round(width * result.png_scale), round(height * result.png_scale)
        head += f", PNG {png_w}x{png_h}"
    lines = [head, "subjects in draw order (id, kind, pen lines):"]
    for subject in result.subjects:
        lines.append(f"  {subject.id} ({subject.kind}): {subject.lines}")
    if result.png_error:
        lines.append(f"no PNG: {result.png_error}")
    lines += [f"warning: {warning}" for warning in result.warnings]
    return "\n".join(lines)
