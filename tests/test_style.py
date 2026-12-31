import dataclasses

import pytest

from nicolaides.errors import StyleError
from nicolaides.style import (
    apply_overrides,
    list_builtin_styles,
    load_style,
    parse_style,
    style_prompt_text,
)
from nicolaides.types import Style


def test_blind_contour_loads_with_its_values_and_defaults():
    style = load_style("blind-contour")
    assert style.meta.id == "blind-contour"
    assert style.line.step == 1.9
    assert style.line.max_turn == 0.9  # not in the file: default from oneline2.hand
    assert style.line.blind.drift == 2.3
    assert style.nib.kind == "chisel"
    assert style.continuity.mode == "one_line_per_subject"
    assert style.continuity.subjects_order == ("frame", "tone", "bubble", "text", "drawing", "shadow")
    assert style.background.kind == "none"  # no [background] section
    assert style.output.size == (700, 990)
    assert style.output.scale == 2.0


def test_brush_manga_loads_with_its_values():
    style = load_style("brush-manga")
    assert style.line.max_turn == 0.35
    assert style.nib.kind == "taper"
    assert style.nib.end_taper == (0.18, 0.30)
    assert style.continuity.subjects_order is None
    assert style.fills.shine_strokes == 4
    assert style.occlusion.mode == "whiteout"
    assert style.background.kind == "wind_lines"
    assert style.background.row_gap == (9.0, 16.0)


def test_load_style_from_path(tmp_path):
    path = tmp_path / "mine.toml"
    path.write_text('[line]\nstep = 3\n')
    style = load_style(str(path))
    assert style.meta.id == "mine"
    assert style.line.step == 3.0
    assert isinstance(style.line.step, float)


def test_unknown_builtin_style_suggests():
    with pytest.raises(StyleError, match='did you mean "brush-manga"'):
        load_style("brush-mange")


def test_list_builtin_styles():
    styles = list_builtin_styles()
    ids = [style_id for style_id, _, _ in styles]
    assert ids == ["blind-contour", "book-ink", "brush-manga", "dotted-contour", "dry-brush", "tattoo-flash"]
    assert all(name and description for _, name, description in styles)


def test_unknown_key_suggests_close_match():
    with pytest.raises(StyleError, match=r'unknown key "line\.stepp" \(did you mean "step"\?\)'):
        parse_style("[line]\nstepp = 2\n")


def test_unknown_section_suggests_close_match():
    with pytest.raises(StyleError, match='unknown key "pressur".*did you mean "pressure"'):
        parse_style("[pressur]\nrange = [0.5, 1.0]\n")


def test_unknown_nested_key_names_full_path():
    with pytest.raises(StyleError, match=r'line\.blind\.drfit.*did you mean "drift"'):
        parse_style("[line.blind]\ndrfit = 1.0\n")


def test_wrong_type_names_path_expected_and_got():
    with pytest.raises(StyleError, match=r'line\.step: expected a number, got string "fast"'):
        parse_style('[line]\nstep = "fast"\n')


def test_wrong_pair_length():
    with pytest.raises(StyleError, match=r"line\.overshoot: expected a list of 2 numbers, got 3 items"):
        parse_style("[line]\novershoot = [0, 1, 2]\n")


def test_bool_is_not_a_number():
    with pytest.raises(StyleError, match="got boolean true"):
        parse_style("[line]\nstep = true\n")


def test_bad_enum_lists_allowed_values():
    with pytest.raises(StyleError, match=r'nib\.kind: "brush" is not allowed; use one of "chisel", "dots", "round", "taper"'):
        parse_style('[nib]\nkind = "brush"\n')


def test_bad_enum_in_list():
    with pytest.raises(StyleError, match="subjects_order"):
        parse_style('[continuity]\nsubjects_order = ["frame", "character"]\n')


def test_invalid_toml():
    with pytest.raises(StyleError, match="not valid TOML"):
        parse_style("[line\n")


def test_overrides_dotted_and_nested():
    base = load_style("blind-contour")
    style = apply_overrides(base, {"line.blind.drift": 1, "nib": {"kind": "round"}})
    assert style.line.blind.drift == 1.0
    assert style.nib.kind == "round"
    assert base.line.blind.drift == 2.3  # input untouched
    assert style.line.step == base.line.step


def test_overrides_list_value():
    style = apply_overrides(Style(), {"continuity.subjects_order": ["drawing", "frame"]})
    assert style.continuity.subjects_order == ("drawing", "frame")


def test_overrides_are_validated():
    with pytest.raises(StyleError, match='did you mean "drift"'):
        apply_overrides(Style(), {"line.blind.drif": 1.0})
    with pytest.raises(StyleError, match="expected a number"):
        apply_overrides(Style(), {"line.step": "big"})
    with pytest.raises(StyleError, match="is not allowed"):
        apply_overrides(Style(), {"background.kind": "dots"})
    with pytest.raises(StyleError, match="is a value, not a section"):
        apply_overrides(Style(), {"line.step.size": 1})
    with pytest.raises(StyleError, match="expected a table"):
        apply_overrides(Style(), {"line": 3})


def test_every_style_field_is_a_frozen_dataclass():
    style = load_style("brush-manga")
    with pytest.raises(dataclasses.FrozenInstanceError):
        style.line.step = 1.0  # type: ignore[misc]


def test_style_prompt_text():
    text = style_prompt_text(load_style("blind-contour"))
    assert text.startswith("Style: Blind contour")
    assert "Do:\n- draw each subject" in text
    assert "Don't:\n- no geometric primitives" in text
