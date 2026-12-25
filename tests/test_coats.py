"""Flat coats, glitter, the spot colour and a route's own width."""

import math
import random

import pytest

from nicolaides.coats import Flecks, flat_between, glitter_between
from nicolaides.compose import compose_scene
from nicolaides.errors import SceneError, StyleError
from nicolaides.region_fills import band_between, inside, outline_halves
from nicolaides.scene import parse_scene
from nicolaides.style import apply_overrides, load_style

STYLE = load_style("tattoo-flash")
RING = [(100 + 60 * math.cos(k * math.pi / 40), 100 + 60 * math.sin(k * math.pi / 40)) for k in range(80)]
EDGES = outline_halves(RING)
SQUARE = '{id = "zone", draw = false, points = [[20, 20], [120, 20], [120, 120], [20, 120]]}'


def drawing(routes: str, extra: str = ""):
    return parse_scene(f'[[subjects]]\nid = "d"\nkind = "drawing"\nroutes = [{routes}]\n{extra}\n')


def colors(scene, style=STYLE) -> set[str]:
    return {path.color for subject in compose_scene(scene, style, 1) for path in subject.paths}


@pytest.mark.parametrize("seed", range(4))
def test_flat_leaves_no_gap_and_stays_inside(seed):
    paths = flat_between(*EDGES, "#f0f", STYLE.line, random.Random(seed))
    pieces = [band_between(*outline_halves(path.points)) for path in paths]
    for x in range(40, 161, 3):
        for y in range(40, 161, 3):
            if math.dist((x, y), (100, 100)) < 58:
                assert any(inside(piece, (x + 0.3, y + 0.3)) for piece in pieces), (x, y)
    assert all(math.dist(point, (100, 100)) < 62.5 for path in paths for point in path.points)


def test_glitter_flecks_lie_on_a_coat_inside_the_band():
    palette = ("#111111", "#222222", "#333333")
    paths = glitter_between(*EDGES, Flecks(gap=4.0, size=3.0), palette, STYLE.line, random.Random(1))
    flecks = [path for path in paths if path.color != palette[0]]
    assert {path.color for path in flecks} == set(palette[1:])
    assert paths.index(flecks[0]) > 0 and paths[0].color == palette[0]
    assert all(math.dist(point, (100, 100)) < 62.5 for path in flecks for point in path.points)
    finer = glitter_between(*EDGES, Flecks(gap=2.0, size=3.0), palette, STYLE.line, random.Random(1))
    assert len(finer) > 2 * len(paths)


@pytest.mark.parametrize("ink", ["black", "white", "spot"])
def test_flat_uses_the_named_ink(ink):
    palette = STYLE.palette
    expected = {"black": palette.ink, "white": palette.white, "spot": palette.spot}[ink]
    assert colors(drawing(SQUARE, f'fills = [{{kind = "flat", area = "zone", ink = "{ink}"}}]\ncover = []')) == {expected}


def test_a_style_without_a_spot_colour():
    """A spot flat is left out (the form stays paper); a spot line is drawn in ink."""
    style = load_style("brush-manga")
    plain = apply_overrides(style, {"background.kind": "none"})
    assert colors(drawing(SQUARE, 'fills = [{kind = "flat", area = "zone", ink = "spot"}]\ncover = []'), plain) == set()
    line = drawing('{id = "a", ink = "spot", points = [[10, 10], [90, 40]]}', "cover = []")
    assert colors(line, plain) == {plain.palette.ink}


@pytest.mark.parametrize("kind", ["flat", "glitter"])
def test_a_style_can_turn_a_coat_off(kind):
    scene = drawing(SQUARE, f'fills = [{{kind = "{kind}", area = "zone"}}]\ncover = []')
    assert colors(scene)
    assert colors(scene, apply_overrides(STYLE, {f"fills.{kind}": "none"})) == set()


@pytest.mark.parametrize("key, value", [("glitter_gap", 5.0), ("glitter_fleck", 4.0)])
def test_glitter_keys_change_the_marks(key, value):
    scene = drawing(SQUARE, 'fills = [{kind = "glitter", area = "zone"}]')
    assert compose_scene(scene, STYLE, 1) != compose_scene(scene, apply_overrides(STYLE, {f"fills.{key}": value}), 1)


def test_glitter_palette_changes_the_marks_and_needs_a_colour():
    scene = drawing(SQUARE, 'fills = [{kind = "glitter", area = "zone"}]\ncover = []')
    assert colors(scene, apply_overrides(STYLE, {"palette.glitter": ["#aabbcc"]})) == {"#aabbcc"}
    with pytest.raises(StyleError, match="palette.glitter"):
        apply_overrides(STYLE, {"palette.glitter": []})


@pytest.mark.parametrize("pattern", ["flat", "glitter"])
def test_a_tone_zone_can_be_a_coat(pattern):
    scene = parse_scene(
        f'[[subjects]]\nid = "t"\nkind = "tone"\npattern = "{pattern}"\npoints = [[20, 20], [120, 20], [70, 120]]\n'
    )
    assert colors(scene)


def test_a_route_has_its_own_width():
    def height(width: str) -> float:
        scene = drawing(f'{{id = "a", {width} points = [[10, 50], [190, 50]]}}', "cover = []")
        ys = [y for subject in compose_scene(scene, STYLE, 1) for path in subject.paths for _, y in path.points]
        return max(ys) - min(ys)

    assert height("width = 20,") > height("") + 8


def test_fill_keys_belong_to_their_kind():
    with pytest.raises(SceneError, match="gap"):
        drawing(SQUARE, 'fills = [{kind = "flat", area = "zone", gap = 3}]')
    with pytest.raises(SceneError, match="ink"):
        drawing(SQUARE, 'fills = [{kind = "flat", area = "zone", ink = "pink"}]')
