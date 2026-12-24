import math
import re
from pathlib import Path

import pytest

from nicolaides.errors import SceneError
from nicolaides.route_helpers import spiral, zigzag
from nicolaides.scene import canvas_size, draw_order, frame_box, load_scene, parse_scene
from nicolaides.style import apply_overrides, load_style
from nicolaides.types import Bubble, Drawing, Frame, Landmark, Shadow, Text

DOCS = Path(__file__).resolve().parent.parent / "src" / "nicolaides" / "docs" / "scene-format.md"

MINIMAL = """
[[subjects]]
id = "dog"
kind = "drawing"
routes = [{id = "a", points = [[0, 0], [10, 10, 0.8]]}]
"""


def doc_example() -> str:
    match = re.search(r"## Example\s+```toml\n(.*?)```", DOCS.read_text(), re.DOTALL)
    assert match, "scene-format.md has no example"
    return match.group(1)


def test_doc_example_parses():
    scene = parse_scene(doc_example())
    assert scene.style == "blind-contour"
    assert scene.seed == 7
    assert scene.canvas == (700, 990)
    assert scene.overrides == {"line.blind.drift": 2.0}
    kinds = [s.kind for s in scene.subjects]
    assert kinds == ["frame", "bubble", "drawing", "shadow", "text"]
    frame, bubble, cat, ground, caption = scene.subjects
    assert isinstance(frame, Frame) and frame.box is None
    assert isinstance(bubble, Bubble) and bubble.text == "Still\nhere..." and bubble.tail == (454, 274)
    assert isinstance(cat, Drawing)
    assert [r.id for r in cat.routes] == ["head", "ear", "eye", "back", "belly"]
    assert cat.routes[1].part == "head" and cat.routes[2].part == "eye"
    assert cat.fills[0].between == ("back", "belly")
    assert isinstance(ground, Shadow) and ground.width == 18
    assert isinstance(caption, Text) and caption.align == "center" and caption.size is None


def test_minimal_scene_defaults():
    scene = parse_scene(MINIMAL)
    assert scene.style is None and scene.seed == 0 and scene.canvas is None
    route = scene.subjects[0].routes[0]
    assert route.points == (Landmark(0, 0, 0.3), Landmark(10, 10, 0.8))
    assert route.part is None and route.ink == "black" and route.width is None


def test_load_scene_from_file(tmp_path):
    path = tmp_path / "s.toml"
    path.write_text(MINIMAL)
    assert load_scene(path).subjects[0].id == "dog"
    with pytest.raises(SceneError, match="not found"):
        load_scene(tmp_path / "missing.toml")


def test_spiral_helper_matches_oneline2():
    scene = parse_scene("""
[[subjects]]
id = "d"
kind = "drawing"
routes = [{id = "eye", spiral = {center = [303, 404], radius = 9}}]
""")
    points = scene.subjects[0].routes[0].points
    assert points == spiral((303, 404), 9, 3.5)
    assert len(points) == 28
    assert points[0] == Landmark(312, 404, 0.9)
    k, n = 5, 28
    assert math.isclose(points[k].y, 404 + math.sin(k * 0.8) * 9 * 1.1 * (1 - k / n * 0.85))


def test_zigzag_helper():
    points = zigzag((365, 852), (365, 866), 230, 15)
    assert len(points) == 16
    assert (points[0].x, points[0].y) == (250, 852)
    assert (points[1].x, round(points[1].y, 6)) == (480, round(852 + 14 / 15, 6))
    assert all(p.detail == 0.3 for p in points)
    scene = parse_scene("""
[[subjects]]
id = "d"
kind = "drawing"
routes = [{id = "z", zigzag = {from = [0, 0], to = [100, 0], width = 10, count = 4, detail = 0.5}}]
""")
    assert scene.subjects[0].routes[0].points == zigzag((0, 0), (100, 0), 10, 4, 0.5)


def scene_error(text: str) -> str:
    with pytest.raises(SceneError) as info:
        parse_scene(text)
    return str(info.value)


def test_unknown_header_key_suggests():
    assert 'did you mean "seed"' in scene_error('sed = 3\n' + MINIMAL)


def test_unknown_subject_key_suggests():
    message = scene_error('[[subjects]]\nid = "b"\nkind = "bubble"\nbox = [0, 0, 10, 10]\ntail = [5, 20]\ntext = "HI"\ntexts = "x"\n')
    assert 'subjects[0] "b": unknown key "texts"' in message
    assert 'did you mean "text"' in message


def test_unknown_kind_suggests():
    message = scene_error('[[subjects]]\nid = "x"\nkind = "bubbel"\n')
    assert '"bubbel" is not allowed' in message and 'did you mean "bubble"' in message


def test_duplicate_subject_ids():
    text = MINIMAL + MINIMAL
    assert 'id "dog" is used more than once' in scene_error(text)


def test_duplicate_route_ids():
    message = scene_error('[[subjects]]\nid = "d"\nkind = "drawing"\nroutes = [{id = "a", points = [[0, 0], [1, 1]]}, {id = "a", points = [[0, 0], [1, 1]]}]\n')
    assert 'id "a" is used more than once' in message


def test_fill_must_reference_existing_routes():
    message = scene_error('[[subjects]]\nid = "d"\nkind = "drawing"\nroutes = [{id = "a", points = [[0, 0], [1, 1]]}]\nfills = [{between = ["a", "b"]}]\n')
    assert 'no route "b" in this drawing' in message


def test_route_needs_exactly_one_source():
    message = scene_error('[[subjects]]\nid = "d"\nkind = "drawing"\nroutes = [{id = "a"}]\n')
    assert "exactly one of points, spiral, zigzag" in message


def test_bad_point_and_detail():
    assert "expected [x, y] or [x, y, detail]" in scene_error(MINIMAL.replace("[0, 0]", "[0]"))
    assert "detail must be between 0 and 1" in scene_error(MINIMAL.replace("0.8", "2"))
    assert 'expected a number, got string "a"' in scene_error(MINIMAL.replace("[0, 0]", '["a", 0]'))


def test_bad_part_suggests():
    message = scene_error(MINIMAL.replace('id = "a",', 'id = "a", part = "haed",'))
    assert 'did you mean "head"' in message


def test_unsupported_text_character_is_named():
    message = scene_error('[[subjects]]\nid = "t"\nkind = "text"\ntext = "Привет"\nat = [10, 10]\n')
    assert "'П' (U+041F)" in message


def test_lowercase_text_is_accepted():
    scene = parse_scene('[[subjects]]\nid = "t"\nkind = "text"\ntext = "still here... ♥"\nat = [10, 10]\nsize = 30\nalign = "left"\n')
    text = scene.subjects[0]
    assert text.size == 30 and text.align == "left"


def test_bad_box():
    message = scene_error('[[subjects]]\nid = "f"\nkind = "frame"\nbox = [10, 10, 5, 50]\n')
    assert "x0 < x1" in message


def test_overrides_are_validated_against_style_schema():
    message = scene_error('[overrides]\n"line.blind.drfit" = 1\n' + MINIMAL)
    assert 'did you mean "drift"' in message
    scene = parse_scene('[overrides]\n"background.kind" = "none"\n' + MINIMAL)
    assert scene.overrides == {"background.kind": "none"}


def test_invalid_toml_and_empty_subjects():
    assert "not valid TOML" in scene_error("[[subjects]\n")
    assert 'missing required key "subjects"' in scene_error('seed = 1\n')


def test_canvas_size_and_frame_box():
    style = load_style("blind-contour")
    scene = parse_scene(MINIMAL)
    assert canvas_size(scene, style) == (700, 990)
    sized = parse_scene("[canvas]\nsize = [400, 300]\n" + MINIMAL)
    assert canvas_size(sized, style) == (400, 300)
    assert frame_box(Frame(id="f"), (400, 300)) == (42, 42, 358, 258)
    assert frame_box(Frame(id="f", box=(1, 2, 3, 4)), (400, 300)) == (1, 2, 3, 4)


def test_draw_order_follows_style():
    scene = parse_scene(doc_example())
    ordered = draw_order(scene.subjects, load_style("blind-contour"))
    assert [s.kind for s in ordered] == ["frame", "bubble", "text", "drawing", "shadow"]
    unordered = draw_order(scene.subjects, load_style("brush-manga"))
    assert unordered == scene.subjects
    partial = apply_overrides(load_style("brush-manga"), {"continuity.subjects_order": ["drawing"]})
    assert [s.kind for s in draw_order(scene.subjects, partial)] == ["drawing", "frame", "bubble", "shadow", "text"]
