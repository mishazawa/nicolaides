import pytest

from nicolaides.errors import StyleError
from nicolaides.render import render, write_outputs
from nicolaides.scene import parse_scene


def test_scene_style_and_seed(small_scene_text, fake_png):
    result = render(parse_scene(small_scene_text))
    assert result.style_id == "brush-manga"
    assert result.seed == 3
    assert result.size == (200, 150)
    assert result.png == b"\x89PNG fake"
    assert [s.id for s in result.subjects][:2] == ["background", "frame"]  # brush-manga has wind lines
    assert 'data-subject="cat"' in result.svg


def test_arguments_win(small_scene_text, fake_png):
    result = render(parse_scene(small_scene_text), style="blind-contour", seed=9)
    assert result.style_id == "blind-contour"
    assert result.seed == 9


def test_no_style_is_an_error(small_scene_text, fake_png):
    text = small_scene_text.replace('style = "brush-manga"', "")
    with pytest.raises(StyleError, match="no style given"):
        render(parse_scene(text))


def test_overrides_scene_then_argument(small_scene_text, fake_png):
    text = small_scene_text.replace(
        "[canvas]", '[overrides]\n"line.blind.drift" = 2.0\n"texture.paper_grain" = 0.1\n\n[canvas]'
    )
    result = render(parse_scene(text), overrides={"line.blind.drift": 3.0})
    assert result.style.line.blind.drift == 3.0
    assert result.style.texture.paper_grain == 0.1


def test_bad_override_names_key(small_scene_text, fake_png):
    with pytest.raises(StyleError, match="did you mean"):
        render(parse_scene(small_scene_text), overrides={"line.blind.drfit": 3.0})


def test_png_only_when_asked(small_scene_text, fake_png):
    result = render(parse_scene(small_scene_text), overrides={"output.formats": ["svg"]})
    assert result.png is None and result.png_error is None
    assert fake_png == []


def test_scale_and_chrome_bin_passed(small_scene_text, fake_png):
    render(parse_scene(small_scene_text), chrome_bin="/c")
    assert fake_png[-1]["chrome_bin"] == "/c"
    assert fake_png[-1]["scale"] == 2


def test_same_input_same_svg(small_scene_text, fake_png):
    scene = parse_scene(small_scene_text)
    assert render(scene).svg == render(scene).svg


def test_write_outputs(tmp_path, small_scene_text, fake_png):
    result = render(parse_scene(small_scene_text))
    written = write_outputs(result, tmp_path / "out" / "pic.png")
    assert [p.name for p in written] == ["pic.png", "pic.svg"]
    assert (tmp_path / "out" / "pic.png").read_bytes() == b"\x89PNG fake"
