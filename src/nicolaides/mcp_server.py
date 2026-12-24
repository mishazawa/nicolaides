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
1. list_styles, then get_style(name): read the style's description, do and don't lists.
2. scene_format: read the scene format once (subjects, routes, landmarks, an example).
3. Write a scene TOML and call render_scene. You get the picture back: look at it.
4. Fix what is off (a landmark in the wrong place, a route in a clumsy order, a missing
   part) and render again. Keep the seed to change only what you edited; change the seed
   for a different take. Pass save_to (an absolute .png path) to keep the files.

Rules for composing a scene:
- A person is kind = "figure": give head_px and either joints (L_sh, R_sh, L_hip, R_hip,
  nose/ears, plus the elbows, wrists, knees, ankles the pose needs; L/R are the person's
  own) or pose = "stand" | "walk" | "sit" | "sit_crossed" | "lie" with at = [x, y]. The
  engine builds the body: two arms, two legs, hands with a thumb, hidden lines left out.
  Add clothes as the figure's own routes. Write a person as raw routes only for what a
  figure cannot do.
- Routes are the path a hand takes, in the order it would go: start where a person would
  start, go around a shape in one direction, keep the travel between routes short.
- Give landmarks, not shapes: 5-12 rough points per contour. The hand adds the wobble,
  overshoot and drift; do not try to draw circles or smooth curves with many points.
  Give a round form smooth = true: the line then bends through its few points.
  Use spiral/zigzag helpers for eyes, curls and shading. Mark fine work (eyes, mouth) with
  detail >= 0.6.
- Painter's order: subjects are drawn in the style's subjects_order (file order within a
  kind); later is on top and covers what is behind. Put the background things first.
  cover = ["route"] on a drawing covers exactly that outline (legs, an arch), [] nothing.
- Shading is a drawing fill of the band between two of its routes: kind = "scribble"
  (solid black), "hatching" (thin parallel strokes; angle, gap, cross) or "screentone"
  (manga dot tone; angle, gap, dot, fade). Grey goes exactly between the two routes.
  Don't fake grey with zigzags. A fill can also use area = "route" (a closed route; give
  that route draw = false to keep its edge un-inked). A kind = "tone" subject is a zone of
  screentone or hatching outlined by hand (points; pattern, fade, outline): grey anywhere,
  like cut tone film. "background.box" in [overrides] keeps the background inside a box
  (e.g. an empty caption zone).
- Use part = head/body/limb/eye so the style's proportions apply. If one part should be
  bigger in this picture, draw it bigger: styles do not single out a part.
- Every subject takes offset = [dx, dy] and scale = s: compose it in its own coordinates,
  then place it. A route with ink = "white" (and width) is a white stroke over the fills.
- The report lists warnings (a form too small for the style, a travel line that will show,
  landmarks off the canvas). Fix the scene until there are none. get_style gives the limits.
- Look at the picture and count what you see (fingers, limbs, eyes). A loose or crooked
  line is the style; a shape you cannot name is an artifact: find the route that made it.
- Lettering: A-Z 0-9 . , ! ? ' - : and the heart; lowercase is drawn as uppercase.
- Coordinates are px in the canvas (default 700x990), x right, y down.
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
