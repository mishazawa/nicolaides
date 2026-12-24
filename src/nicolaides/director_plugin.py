"""reminiscor-director plugin entry point (plugin API 1): `nicolaides-director draw`.

An edge module: reads one JSON request from stdin, draws, writes files into `out_dir`, and
prints one JSON line as the LAST line of stdout. Everything else goes to stderr.

Request: {"api", "plugin", "command": "draw",
          "inputs": {"scene", "style"?, "style_file"?, "seed"?},
          "config": {"default_style", "write_svg", "chrome_bin"}, "out_dir"}
Style: inputs.style_file > inputs.style > the scene's `style` > config.default_style.
Seed: inputs.seed (a JSON number, cast to int) > the scene's `seed`.
Reply: {"outputs": {"image": "drawing.png", "svg": "drawing.svg"?}, "note": "..."}
Errors: {"error": "<the engine's message>"} and exit code 1.
"""

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TextIO

from .render import RenderResult, render
from .scene import load_scene

IMAGE_NAME = "drawing.png"
SVG_NAME = "drawing.svg"
COMMANDS = ("draw",)


class PluginError(Exception):
    """A request the plugin can't serve; the message goes back to the director as is."""


def main(argv: Sequence[str] | None = None) -> int:
    """Run one request: argv[0] is the command (default "draw"), the request JSON is on stdin.

    Returns the exit code (the console script passes it to sys.exit).
    """
    args = list(sys.argv[1:] if argv is None else argv)
    return run(args, sys.stdin, sys.stdout)


def run(args: list[str], stdin: TextIO, stdout: TextIO) -> int:
    """Read the request, draw, print the reply line; returns the exit code."""
    try:
        request = read_request(stdin.read())
        command = args[0] if args else request.get("command", "draw")
        if command not in COMMANDS:
            raise PluginError(f'unknown command "{command}"; this plugin has: {", ".join(COMMANDS)}')
        reply = draw(request)
    except Exception as exc:  # every failure becomes the director's {"error": ...}
        print(f"nicolaides: {type(exc).__name__}: {exc}", file=sys.stderr)
        stdout.write(json.dumps({"error": str(exc)}) + "\n")
        stdout.flush()
        return 1
    stdout.write(json.dumps(reply) + "\n")
    stdout.flush()
    return 0


def read_request(text: str) -> dict[str, Any]:
    try:
        request = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PluginError(f"the request on stdin is not JSON: {exc}") from exc
    if not isinstance(request, dict):
        raise PluginError("the request on stdin must be a JSON object")
    return request


def draw(request: dict[str, Any]) -> dict[str, Any]:
    """Render inputs.scene and write drawing.png (+ drawing.svg) into out_dir; the reply."""
    inputs = as_object(request.get("inputs", {}), "inputs")
    config = as_object(request.get("config", {}), "config")
    out_dir = request.get("out_dir")
    if not isinstance(out_dir, str) or not out_dir:
        raise PluginError("the request has no out_dir")
    scene_path = inputs.get("scene")
    if not isinstance(scene_path, str) or not scene_path:
        raise PluginError("inputs.scene is required: a scene .toml file")

    scene = load_scene(scene_path)
    style = pick_style(inputs, config, scene.style)
    seed = pick_seed(inputs)
    chrome_bin = config.get("chrome_bin") or None
    result = render(scene, style=style, seed=seed, chrome_bin=chrome_bin)
    if result.png is None:
        raise PluginError(result.png_error or 'the style\'s output.formats has no "png"')

    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / IMAGE_NAME).write_bytes(result.png)
    outputs = {"image": IMAGE_NAME}
    if config.get("write_svg"):
        (folder / SVG_NAME).write_text(result.svg, encoding="utf-8")
        outputs["svg"] = SVG_NAME
    return {"outputs": outputs, "note": note(result)}


def pick_style(inputs: dict[str, Any], config: dict[str, Any], scene_style: str | None) -> str | None:
    """inputs.style_file > inputs.style > the scene's style > config.default_style."""
    for value in (inputs.get("style_file"), inputs.get("style"), scene_style, config.get("default_style")):
        if isinstance(value, str) and value:
            return value
    return None


def pick_seed(inputs: dict[str, Any]) -> int | None:
    """inputs.seed as an int (JSON numbers may arrive as floats); None = the scene's seed."""
    value = inputs.get("seed")
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError) as exc:
        raise PluginError(f"inputs.seed must be a number, got {value!r}") from exc


def note(result: RenderResult) -> str:
    """One line for the director: style, seed, size and the subjects drawn."""
    width, height = result.size
    drawn = ", ".join(f"{s.id} ({s.kind})" for s in result.subjects)
    text = f"style {result.style_id}, seed {result.seed}, {width}x{height}; drew {drawn}"
    if result.warnings:
        text += "; warnings: " + " | ".join(result.warnings)
    return text


def as_object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PluginError(f"{name} must be a JSON object")
    return value
