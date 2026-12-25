"""MCP server (stdio): lets an agent read styles, write a scene, render it and look at it.

The only module that imports `mcp`. The tool functions below are plain functions (tests call
them directly); `build_server` registers them on an MCPServer.
"""

from pathlib import Path
from typing import Any

from mcp.server.mcpserver import Image, MCPServer

from .errors import StyleError
from .lint import limits_text
from .png import PngBackendError, svg_to_png
from .render import RenderResult, render, summary
from .scene import parse_scene, scene_format_doc
from .style import list_builtin_styles, load_style, style_prompt_text, style_source

PREVIEW_SCALE = 1.0  # the image shown to the agent; saved files use the style's output.scale

INSTRUCTIONS = """\
Nicolaides draws pictures by hand: every mark is a simulated pen moving through rough
landmarks you give it. You describe WHAT to draw as a scene (TOML); a style says HOW.

Workflow:
1. list_styles, then get_style(name): its do and don't lists and its Limits line (the
   smallest form it can draw) are part of the brief.
2. scene_format, once: every subject kind and key, with an example.
3. Write a scene and call render_scene. Clear the warnings in its report (a form too small
   for the style, a travel line that will show, landmarks off the canvas).
4. Look at the picture. A loose or crooked line is the style. Count fingers, limbs and
   eyes, and name every shape: one you cannot name is an artifact, so find the route that
   made it, fix the scene and render again with the same seed. A new seed is a new take.
   Pass save_to (an absolute .png path) to keep the files.

Composing:
- A person is kind = "figure" (joints or a named pose): the engine builds the body, the
  hands and what hides what. Raw routes are for what a figure cannot do.
- A route is the path a hand takes: 5-12 rough landmarks per contour, in the order a hand
  would go, each route starting near where the last one ended. smooth = true for a round
  form; detail >= 0.6 for fine work (eyes, a mouth).
- Subjects are drawn back to front; later covers earlier.
- Colour: flat fills and routes with ink = "spot" use the style's one extra colour, if it
  has one (tattoo-flash); glitter is a fill too.
- Grey is a fill (hatching or screentone) or a tone subject, never a zigzag route.
- A part that should be bigger is drawn bigger: styles bend a whole drawing, not one part.
- Lettering: A-Z 0-9 . , ! ? ' - : and the heart; lowercase is drawn as uppercase.
"""


def list_styles() -> str:
    """List the built-in styles: id, name and description."""
    blocks = []
    for style_id, name, description in list_builtin_styles():
        blocks.append(f"{style_id}: {name}\n{description}")
    return "\n\n".join(blocks)


def get_style(name: str) -> str:
    """A style's prompt (description, do, don't) for composing a scene, then its full TOML.

    name: a built-in style id (see list_styles) or a path to a style .toml file.
    """
    try:
        style = load_style(name)
        source = style_source(name)
    except StyleError as exc:
        return f"Error: {exc}"
    return f"{style_prompt_text(style)}\n{limits_text(style)}\n\n--- style TOML ---\n{source}"


def scene_format() -> str:
    """The scene format reference: header, subject kinds, routes, landmarks, an example."""
    return scene_format_doc()


def render_scene(
    scene_toml: str,
    style: str | None = None,
    seed: int | None = None,
    overrides: dict[str, Any] | None = None,
    save_to: str | None = None,
) -> list[str | Image]:
    """Render a scene and return the picture to look at, plus a short report.

    scene_toml: the scene as TOML text (see scene_format).
    style: built-in style id or style .toml path; default: the scene's `style`.
    seed: default: the scene's `seed`. Same seed + same scene = same drawing.
    overrides: style keys to change, dotted, e.g. {"line.blind.drift": 2.0}; applied after
        the scene's own [overrides].
    save_to: optional .png path (absolute is safest) to also write the full-size PNG and
        the SVG next to it.
    """
    try:
        scene = parse_scene(scene_toml, "scene")
        used_seed = None if seed is None else int(seed)
        result = render(
            scene, style=style, seed=used_seed, overrides=overrides, png_scale=PREVIEW_SCALE
        )
    except ValueError as exc:  # SceneError, StyleError, an unknown glyph: the engine's message
        return [f"Error: {exc}"]
    except Exception as exc:  # an engine failure must come back as text, not a crash
        return [f"Error while drawing: {type(exc).__name__}: {exc}"]
    report = summary(result)
    if save_to:
        try:
            report += "\n" + save_files(result, save_to)
        except OSError as exc:
            report += f"\nnot saved: {exc}"
    if result.png is None:
        return [f"{report}\n\nSVG:\n{result.svg}"]
    return [Image(data=result.png, format="png"), report]


def save_files(result: RenderResult, save_to: str) -> str:
    """Write the full-size PNG and the SVG; a line naming the files (or the error)."""
    target = Path(save_to).expanduser()
    if target.is_dir() or save_to.endswith(("/", "\\")):
        target = target / "scene.png"
    if target.suffix.lower() != ".png":
        target = target.with_name(target.name + ".png")
    target.parent.mkdir(parents=True, exist_ok=True)
    svg_path = target.with_suffix(".svg")
    svg_path.write_text(result.svg, encoding="utf-8")
    saved = [str(svg_path.resolve())]
    error = ""
    try:
        target.write_bytes(svg_to_png(result.svg, result.style.output.scale))
        saved.insert(0, str(target.resolve()))
    except PngBackendError as exc:
        error = f" (PNG not written: {exc})"
    return "saved: " + ", ".join(saved) + error


def build_server() -> MCPServer:
    server = MCPServer(name="nicolaides", instructions=INSTRUCTIONS)
    for tool in (list_styles, get_style, scene_format):
        server.tool(structured_output=False)(tool)
    server.tool(structured_output=False)(render_scene)
    return server


def main() -> None:
    build_server().run("stdio")
