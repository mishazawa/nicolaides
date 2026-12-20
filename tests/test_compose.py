"""The compose step: scene + style + seed -> ink per subject, on the example dog scene."""

import dataclasses
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from nicolaides.compose import BACKGROUND_ID, compose_scene
from nicolaides.drawing_marks import route_strokes
from nicolaides.errors import SceneError
from nicolaides.glyphs import glyph_for
from nicolaides.render import render
from nicolaides.scene import load_scene, parse_scene
from nicolaides.scene_types import Bubble, Route, Text
from nicolaides.style import apply_overrides, builtin_style_ids, load_style
from nicolaides.types import Landmark

DOG = Path(__file__).resolve().parents[1] / "examples" / "dog.toml"
NS = "{http://www.w3.org/2000/svg}"
MODES = ("free", "one_line_per_subject", "one_line")


def dog():
    return load_scene(DOG)


def with_mode(style_id: str, mode: str, **more):
    return apply_overrides(load_style(style_id), {"continuity.mode": mode, **more})


def by_id(subjects):
    return {s.id: s for s in subjects}


def with_caption(scene):
    caption = Text(id="caption", text="Waiting", at=(350.0, 930.0))
    return dataclasses.replace(scene, subjects=(*scene.subjects, caption))


def edit_bubble(scene):
    edited = tuple(
        dataclasses.replace(s, text="STILL\nTHERE") if isinstance(s, Bubble) else s for s in scene.subjects
    )
    return dataclasses.replace(scene, subjects=edited)


# ---------------------------------------------------------------- determinism and the per-subject RNG


@pytest.mark.parametrize("mode", MODES)
def test_same_input_same_ink(mode):
    style = with_mode("brush-manga", mode)
    assert compose_scene(dog(), style, 7) == compose_scene(dog(), style, 7)


def test_other_seed_other_ink():
    style = load_style("blind-contour")
    assert compose_scene(dog(), style, 7) != compose_scene(dog(), style, 8)


@pytest.mark.parametrize("mode", ["free", "one_line_per_subject"])
@pytest.mark.parametrize("style_id", ["blind-contour", "brush-manga"])
def test_editing_one_subject_leaves_the_others(style_id, mode):
    style = with_mode(style_id, mode)
    before = by_id(compose_scene(dog(), style, 7))
    after = by_id(compose_scene(edit_bubble(dog()), style, 7))
    assert before["bubble"] != after["bubble"]
    for subject_id in before:
        if subject_id != "bubble":
            assert before[subject_id] == after[subject_id], subject_id


def test_one_line_runs_through_everything():
    """In one_line mode the pen never lifts: an edit changes the one line, so the other
    subjects' ink changes too (the documented exception to the per-subject RNG)."""
    style = with_mode("blind-contour", "one_line")
    before = by_id(compose_scene(dog(), style, 7))
    after = by_id(compose_scene(edit_bubble(dog()), style, 7))
    assert before["dog"] != after["dog"]


# ---------------------------------------------------------------- one line per subject (data-lines)


def svg_lines(svg: str) -> dict[str, tuple[str, int]]:
    root = ET.fromstring(svg)
    groups = root.findall(f".//{NS}g[@data-subject]")
    return {g.get("data-subject"): (g.get("data-kind"), int(g.get("data-lines"))) for g in groups}


def test_blind_contour_is_one_line_per_subject(fake_png):
    result = render(with_caption(dog()), style="blind-contour")
    lines = svg_lines(result.svg)
    assert set(lines) == {"frame", "bubble", "caption", "dog", "ground"}
    for subject_id, (kind, count) in lines.items():
        if kind == "text":
            assert count == sum(len(glyph_for(c).strokes) for c in "WAITING")  # its letter strokes
        else:
            assert count == 1, subject_id


def test_one_line_mode_gives_every_subject_one_line():
    style = with_mode("brush-manga", "one_line")
    for subject in compose_scene(with_caption(dog()), style, 7):
        if subject.id != BACKGROUND_ID:
            assert subject.lines == 1, subject.id


def test_free_mode_lifts_the_pen():
    lines = by_id(compose_scene(dog(), load_style("brush-manga"), 7))
    assert lines["frame"].lines == 4
    assert lines["dog"].lines > len(dog().subjects[2].routes)  # hairpins split routes
    assert lines["ground"].lines > 1  # scribble rows


def test_pen_lifts_at_hairpins_only_when_free():
    leg = Route("leg", tuple(Landmark(x, y) for x, y in [(0, 0), (0, 100), (2, 0), (40, 10)]))
    assert len(route_strokes(leg, free=True)) == 2
    assert len(route_strokes(leg, free=False)) == 1


# ---------------------------------------------------------------- occlusion


def leading_white(paths, white: str) -> int:
    count = 0
    for path in paths:
        if path.color != white:
            break
        count += 1
    return count


@pytest.mark.parametrize("mode", MODES)
def test_brush_manga_whites_out_before_drawing(mode):
    style = with_mode("brush-manga", mode)
    subjects = by_id(compose_scene(with_caption(dog()), style, 7))
    for subject_id in ("dog", "bubble", "caption"):
        assert leading_white(subjects[subject_id].paths, style.palette.white) > 5, subject_id


def test_no_whiteout_without_occlusion():
    style = apply_overrides(load_style("brush-manga"), {"occlusion.mode": "none"})
    subjects = by_id(compose_scene(dog(), style, 7))
    assert leading_white(subjects["dog"].paths, style.palette.white) == 0


def test_skip_hidden_lines_false_moves_whiteout_under_everything():
    style = apply_overrides(load_style("brush-manga"), {"occlusion.skip_hidden_lines": False})
    subjects = by_id(compose_scene(dog(), style, 7))
    assert leading_white(subjects["dog"].paths, style.palette.white) == 0
    background = subjects[BACKGROUND_ID].paths
    assert background[-1].color == style.palette.white  # white-outs follow the wind lines


def test_background_comes_first_and_only_when_asked():
    brush = compose_scene(dog(), load_style("brush-manga"), 7)
    assert brush[0].id == BACKGROUND_ID and brush[0].kind == "background"
    blind = compose_scene(dog(), load_style("blind-contour"), 7)
    assert BACKGROUND_ID not in by_id(blind)


# ---------------------------------------------------------------- shadows that follow a drawing


def shadow_box(style_id: str):
    style = load_style(style_id)
    paths = by_id(compose_scene(dog(), style, 7))["ground"].paths
    xs = [x for p in paths for x, _ in p.points]
    ys = [y for p in paths for _, y in p.points]
    return min(xs), max(xs), sum(ys) / len(ys)


def test_shadow_follows_the_feet():
    blind = shadow_box("blind-contour")  # body_scale (0.72, 0.86): feet higher, closer together
    brush = shadow_box("brush-manga")  # body_scale 1: feet where the scene put them
    assert blind[2] < brush[2] - 20
    assert blind[1] - blind[0] < brush[1] - brush[0]


def test_background_id_is_reserved():
    text = DOG.read_text().replace('id = "ground"', 'id = "background"')
    with pytest.raises(SceneError, match="reserved"):
        parse_scene(text)


def test_follows_must_name_a_drawing():
    text = DOG.read_text().replace('follows = "dog"', 'follows = "dgo"')
    with pytest.raises(SceneError, match='did you mean "dog"'):
        parse_scene(text)


# ---------------------------------------------------------------- the example renders everywhere


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("style_id", builtin_style_ids())
def test_every_style_and_mode_renders_the_dog(style_id, mode, fake_png):
    result = render(with_caption(dog()), style=style_id, overrides={"continuity.mode": mode})
    root = ET.fromstring(result.svg)
    for group in root.findall(f".//{NS}g[@data-subject]"):
        assert group.findall(f"{NS}path"), group.get("data-subject")
    lines = svg_lines(result.svg)
    assert all(count >= 1 for kind, count in lines.values() if kind != BACKGROUND_ID)


@pytest.mark.parametrize("style_id", ["blind-contour", "brush-manga"])
def test_example_renders_to_png(style_id):
    result = render(dog(), style=style_id, png_scale=0.25)
    assert result.png is not None and result.png.startswith(b"\x89PNG")


# ---------------------------------------------------------------- the keys compose reads


KEY_CHANGES = {
    "continuity.mode": "one_line",
    "continuity.subjects_order": ["drawing", "shadow", "frame", "bubble", "text"],
    "occlusion.skip_hidden_lines": False,
    "palette.paper": "#ffffff",
    "output.size": [600, 900],
}


@pytest.mark.parametrize("key", sorted(KEY_CHANGES))
def test_continuity_occlusion_palette_and_output_keys_matter(key, fake_png):
    scene = dataclasses.replace(dog(), canvas=None)  # so output.size is the canvas
    base = load_style("brush-manga")
    changed = apply_overrides(base, {key: KEY_CHANGES[key]})
    assert changed != base
    assert render(scene, style=changed).svg != render(scene, style=base).svg


def test_subjects_order_sets_the_groups_order(fake_png):
    style = apply_overrides(load_style("brush-manga"), {"continuity.subjects_order": ["bubble", "drawing"]})
    result = render(dog(), style=style)
    order = re.findall(r'data-subject="([^"]+)"', result.svg)
    assert order == [BACKGROUND_ID, "bubble", "dog", "frame", "ground"]
