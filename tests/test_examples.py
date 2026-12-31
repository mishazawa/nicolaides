"""The README's scenes in examples/ must stay valid and draw in the style they name
(dog.toml names none: the README renders it with --style, so blind-contour here)."""

from pathlib import Path

import pytest

from nicolaides.render import render
from nicolaides.scene import load_scene

EXAMPLES = sorted((Path(__file__).parent.parent / "examples").glob("*.toml"))


def test_examples_exist() -> None:
    assert [path.name for path in EXAMPLES] == ["dog.toml", "flash.toml", "petinoh.toml", "zones.toml"]


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda path: path.name)
def test_example_draws_in_its_style(example: Path) -> None:
    scene = load_scene(example)
    result = render(scene, style=scene.style or "blind-contour", overrides={"output.formats": ["svg"]})
    assert "<svg" in result.svg
