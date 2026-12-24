"""Command-line interface: `nicolaides render | styles | style | check | scene-format | joints`."""

import argparse
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .errors import SceneError, StyleError
from .photo_joints import MIN_CONFIDENCE, PhotoJointsError, photo_figure
from .png import PngBackendError
from .render import render, resolve_style, summary, write_outputs
from .scene import load_scene, parse_scene, scene_format_doc
from .lint import limits_text, scene_warnings
from .style import list_builtin_styles, load_style, parse_style, style_prompt_text, style_source


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI; returns the exit code (0 = ok, 1 = error, 2 = bad usage)."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (SceneError, StyleError, PngBackendError, PhotoJointsError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nicolaides",
        description="Headless drawing engine: every mark is made by a simulated hand.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    draw = commands.add_parser("render", help="render a scene to PNG and SVG")
    draw.add_argument("scene", help="scene .toml file")
    draw.add_argument("--style", help="built-in style id or a style .toml path (default: the scene's)")
    draw.add_argument("--seed", type=int, help="random seed (default: the scene's)")
    draw.add_argument("-o", "--out", help="output .png or .svg path (default: SCENE name .png)")
    draw.add_argument(
        "--set",
        dest="overrides",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help='style override, value as a TOML literal: --set line.blind.drift=2.0 --set background.kind=none',
    )
    draw.set_defaults(run=run_render)

    styles = commands.add_parser("styles", help="list built-in styles")
    styles.set_defaults(run=run_styles)

    style = commands.add_parser("style", help="print a style's prompt text and its TOML")
    style.add_argument("name", help="built-in style id or a style .toml path")
    style.set_defaults(run=run_style)

    check = commands.add_parser("check", help="validate a style or scene file")
    check.add_argument("file", help="a style or scene .toml file")
    check.add_argument("--style", help="for a scene: the style to check it against (default: the scene's)")
    check.set_defaults(run=run_check)

    doc = commands.add_parser("scene-format", help="print the scene format reference")
    doc.set_defaults(run=run_scene_format)

    joints = commands.add_parser(
        "joints", help="print a figure subject with the joints of the person in a photo (needs the photo extra)"
    )
    joints.add_argument("photo", help="an image file with one person")
    joints.add_argument("--model", help="MediaPipe pose model .task file (default: $NICOLAIDES_POSE_MODEL, then the cache)")
    joints.add_argument("--scale", type=float, default=1.0, help="canvas px per photo px (default 1)")
    joints.add_argument(
        "--min-confidence", type=float, default=MIN_CONFIDENCE,
        help=f"joints the detector is less sure of are left out (default {MIN_CONFIDENCE})",
    )
    joints.add_argument("--id", default="person", help='id of the subject (default "person")')
    joints.set_defaults(run=run_joints)
    return parser


def run_render(args: argparse.Namespace) -> int:
    scene = load_scene(args.scene)
    overrides = parse_assignments(args.overrides)
    result = render(scene, style=args.style, seed=args.seed, overrides=overrides)
    out = args.out or Path(args.scene).with_suffix(".png").name
    written = write_outputs(result, out)
    print(summary(result))
    for path in written:
        print(f"wrote {path}")
    if result.png_error:
        print(f"error: {result.png_error}", file=sys.stderr)
        return 1
    return 0


def run_styles(args: argparse.Namespace) -> int:
    for style_id, name, description in list_builtin_styles():
        first_line = description.splitlines()[0] if description else ""
        print(f"{style_id}\t{name}\t{first_line}")
    return 0


def run_style(args: argparse.Namespace) -> int:
    style = load_style(args.name)
    print(style_prompt_text(style))
    print(limits_text(style))
    print("--- TOML ---")
    print(style_source(args.name))
    return 0


def run_check(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if not path.is_file():
        raise ValueError(f"file not found: {args.file}")
    text = path.read_text(encoding="utf-8")
    if looks_like_scene(text):
        scene = parse_scene(text, str(path))
        print(f"OK: scene {path} ({len(scene.subjects)} subjects)")
        style_name = args.style or scene.style
        if style_name is None:
            print("no style named (in the scene or with --style): warnings need one")
        else:
            style = resolve_style(scene, style_name, None)
            for warning in scene_warnings(scene, style):
                print(f"warning: {warning}")
    else:
        style = parse_style(text, str(path))
        print(f"OK: style {path} ({style.meta.id or path.stem})")
    return 0


def run_scene_format(args: argparse.Namespace) -> int:
    print(scene_format_doc())
    return 0


def run_joints(args: argparse.Namespace) -> int:
    print(photo_figure(args.photo, args.model, args.scale, args.min_confidence, args.id))
    return 0


def looks_like_scene(toml_text: str) -> bool:
    """A scene has [[subjects]]; anything else is treated as a style."""
    try:
        data = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError:
        return "[[subjects]]" in toml_text
    return "subjects" in data


def parse_assignments(items: Sequence[str]) -> dict[str, Any]:
    """["line.step=2", "background.kind=none"] -> {"line.step": 2, "background.kind": "none"}."""
    result: dict[str, Any] = {}
    for item in items:
        key, sep, raw = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f'--set expects KEY=VALUE, got "{item}"')
        result[key.strip()] = parse_toml_value(raw.strip())
    return result


def parse_toml_value(raw: str) -> Any:
    """A TOML literal (2, 1.5, true, [1, 2], "x"); a bare word that isn't one is a string."""
    try:
        return tomllib.loads(f"value = {raw}")["value"]
    except tomllib.TOMLDecodeError:
        return raw


if __name__ == "__main__":
    sys.exit(main())
