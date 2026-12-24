"""Scene warnings, subject placement (offset, scale), white routes, style weights."""

import pytest

from nicolaides.errors import SceneError
from nicolaides.lint import limits_text, scene_warnings, smallest_shape
from nicolaides.render import render, summary
from nicolaides.scene import parse_scene
from nicolaides.style import apply_overrides, load_style
from nicolaides.style_types import white_color

SVG_ONLY = {"output.formats": ["svg"]}


def scene(body: str, header: str = "") -> str:
    return f'seed = 1\n{header}\n[canvas]\nsize = [400, 400]\n{body}'


def drawing(routes: str, extra: str = "") -> str:
    return f'[[subjects]]\nid = "d"\nkind = "drawing"\n{extra}\nroutes = [{routes}]\n'


# ---------------------------------------------------------------- warnings


def test_a_plain_scene_has_no_warnings():
    text = scene(drawing('{id = "a", points = [[50, 50], [200, 60], [300, 200], [200, 300]]}'))
    assert scene_warnings(parse_scene(text), load_style("book-ink")) == []


def test_a_tiny_closed_form_is_reported():
    loop = '{id = "eye", points = [[100, 100], [106, 100], [106, 106], [100, 106], [100, 100]]}'
    (warning,) = scene_warnings(parse_scene(scene(drawing(loop))), load_style("book-ink"))
    assert '"eye"' in warning and "closed form" in warning and "6 px" in warning


def test_narrow_fingers_are_reported_and_wide_ones_are_not():
    def comb(width: float) -> str:
        points = [[100, 100], [100, 200], [100 + width, 200], [100 + width, 100]]
        return drawing(f'{{id = "finger", points = {points}}}')

    style = load_style("book-ink")
    (warning,) = scene_warnings(parse_scene(scene(comb(4))), style)
    assert "U-turn" in warning and '"finger"' in warning
    assert scene_warnings(parse_scene(scene(comb(30))), style) == []


def test_a_long_travel_is_reported_only_in_one_line_styles():
    routes = '{id = "a", points = [[20, 20], [60, 30]]}, {id = "b", points = [[350, 350], [380, 380]]}'
    text = scene(drawing(routes))
    (warning,) = scene_warnings(parse_scene(text), load_style("blind-contour"))
    assert 'end of "a"' in warning and 'start of "b"' in warning
    assert scene_warnings(parse_scene(text), load_style("book-ink")) == []


def test_landmarks_outside_the_canvas_are_reported():
    text = scene(drawing('{id = "a", points = [[50, 50], [500, 60]]}'))
    (warning,) = scene_warnings(parse_scene(text), load_style("book-ink"))
    assert "outside the canvas 400x400" in warning


def test_a_render_carries_the_warnings_in_its_summary():
    text = scene(drawing('{id = "a", points = [[50, 50], [500, 60]]}'))
    result = render(parse_scene(text), style="book-ink", overrides=SVG_ONLY)
    assert len(result.warnings) == 1 and "warning: " in summary(result)


def test_limits_follow_the_style():
    thin, bold = load_style("dotted-contour"), load_style("book-ink")
    assert smallest_shape(thin) < smallest_shape(bold)
    assert "lifts between routes" in limits_text(bold)
    assert "never lifts" in limits_text(load_style("blind-contour"))


# ---------------------------------------------------------------- offset and scale


def test_offset_and_scale_place_a_drawing():
    plain = parse_scene(scene(drawing('{id = "a", points = [[10, 20], [30, 40]]}')))
    placed = parse_scene(scene(drawing('{id = "a", points = [[10, 20], [30, 40]]}', "offset = [100, 50]\nscale = 2")))
    before, after = plain.subjects[0].routes[0].points, placed.subjects[0].routes[0].points
    assert [(m.x, m.y) for m in before] == [(10, 20), (30, 40)]
    assert [(m.x, m.y) for m in after] == [(120, 90), (160, 130)]
    assert after[0].detail == before[0].detail


@pytest.mark.parametrize(
    "subject, check",
    [
        ('kind = "bubble"\nbox = [10, 10, 60, 40]\ntail = [20, 60]\ntext = "HI"', lambda s: s.box == (120, 70, 220, 130) and s.tail == (140, 170)),
        ('kind = "text"\ntext = "HI"\nat = [10, 10]\nsize = 20', lambda s: s.at == (120, 70) and s.size == 40),
        ('kind = "shadow"\npoints = [[0, 0], [10, 0]]\nwidth = 6', lambda s: s.width == 12 and s.points[1].x == 120),
        ('kind = "tone"\npoints = [[0, 0], [10, 0], [10, 10]]', lambda s: (s.points[2].x, s.points[2].y) == (120, 70)),
        ('kind = "frame"\nbox = [0, 0, 50, 50]', lambda s: s.box == (100, 50, 200, 150)),
        ('kind = "frame"', lambda s: s.box is None),
    ],
)
def test_every_kind_takes_offset_and_scale(subject, check):
    text = scene(f'[[subjects]]\nid = "s"\noffset = [100, 50]\nscale = 2\n{subject}\n')
    assert check(parse_scene(text).subjects[0])


def test_scale_must_be_positive():
    with pytest.raises(SceneError, match="scale"):
        parse_scene(scene(drawing('{id = "a", points = [[1, 1], [2, 2]]}', "scale = 0")))


# ---------------------------------------------------------------- removed key, white routes, weights


def test_side_is_refused_with_a_reason():
    with pytest.raises(SceneError, match="side: this key was removed"):
        parse_scene(scene(drawing('{id = "a", side = "right", points = [[1, 1], [2, 2]]}')))


WHITE_SCENE = scene(
    drawing(
        '{id = "a", points = [[50, 50], [50, 300]]}, {id = "b", points = [[250, 50], [250, 300]]}, '
        '{id = "ray", ink = "white", width = 12, points = [[30, 100], [280, 220]]}',
        'fills = [{kind = "scribble", between = ["a", "b"]}]',
    )
)


@pytest.mark.parametrize("style_id", ["book-ink", "blind-contour"])
def test_a_white_route_is_drawn_last_in_white_and_is_not_a_pen_line(style_id):
    overrides = {**SVG_ONLY, "fills.solid_black": "scribble", "palette.white": "#fefefe"}
    result = render(parse_scene(WHITE_SCENE), style=style_id, overrides=overrides)
    without = render(parse_scene(WHITE_SCENE.replace(', {id = "ray"', ', {draw = false, id = "ray"')), style=style_id, overrides=overrides)
    (subject,) = [s for s in result.subjects if s.id == "d"]
    (plain,) = [s for s in without.subjects if s.id == "d"]
    assert subject.paths[-1].color == "#fefefe"
    assert subject.lines == plain.lines  # white strokes are not counted
    black = [p for p in subject.paths if p.color != "#fefefe"]
    assert black and subject.paths.index(black[-1]) < len(subject.paths) - 1


def test_white_defaults_to_the_paper():
    style = apply_overrides(load_style("dotted-contour"), {"palette.paper": "#eeeeee"})
    assert style.palette.white is None and white_color(style.palette) == "#eeeeee"
    assert white_color(load_style("brush-manga").palette) == "#fbfaf6"


@pytest.mark.parametrize("key", ["weights.frame", "weights.bubble", "weights.tone_outline"])
@pytest.mark.parametrize("style_id", ["book-ink", "blind-contour"])
def test_weights_change_the_outlines(key, style_id):
    text = scene(
        '[[subjects]]\nid = "f"\nkind = "frame"\n'
        '[[subjects]]\nid = "b"\nkind = "bubble"\nbox = [100, 60, 300, 160]\ntail = [150, 200]\ntext = "HI"\n'
        '[[subjects]]\nid = "t"\nkind = "tone"\noutline = true\npoints = [[60, 250], [200, 250], [200, 350], [60, 350]]\n'
    )
    base = render(parse_scene(text), style=style_id, overrides=SVG_ONLY)
    changed = render(parse_scene(text), style=style_id, overrides={**SVG_ONLY, key: 2.0})
    assert base.svg != changed.svg


def test_no_ink_filter_when_the_texture_is_off():
    text = scene(drawing('{id = "a", points = [[50, 50], [200, 60]]}'))
    off = {**SVG_ONLY, "texture.ink_edge_roughness": 0.0, "texture.ink_breakup": 0.0}
    assert 'filter="url(#ink)"' not in render(parse_scene(text), style="book-ink", overrides=off).svg
    assert 'filter="url(#ink)"' in render(parse_scene(text), style="book-ink", overrides=SVG_ONLY).svg
