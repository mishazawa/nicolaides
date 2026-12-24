"""The drawing skill's worked examples must stay valid scenes in every built-in style."""

import json
import tomllib
from pathlib import Path

import pytest

from nicolaides.render import render
from nicolaides.scene import load_scene
from nicolaides.style import list_builtin_styles

SKILL_DIR = Path(__file__).parent.parent / "skills" / "nicolaides"
EXAMPLES = sorted(SKILL_DIR.glob("*.toml"))
STYLES = [style_id for style_id, _, _ in list_builtin_styles()]


def test_the_skill_has_examples() -> None:
    assert [path.name for path in EXAMPLES] == ["figure.toml", "person.toml", "seated.toml"]


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda path: path.name)
@pytest.mark.parametrize("style", STYLES)
def test_example_draws_in_every_style(example: Path, style: str) -> None:
    result = render(load_scene(example), style=style, overrides={"output.formats": ["svg"]})
    assert "<svg" in result.svg


def test_skill_names_every_builtin_style() -> None:
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    for style in STYLES:
        assert f"`{style}`" in text


def test_plugin_starts_the_mcp_server_that_exists() -> None:
    manifest = json.loads((SKILL_DIR.parent.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    args = manifest["mcpServers"]["nicolaides"]["args"]
    scripts = tomllib.loads((SKILL_DIR.parent.parent / "pyproject.toml").read_text(encoding="utf-8"))["project"]["scripts"]
    assert args[-1] in scripts
