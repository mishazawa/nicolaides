import string

import pytest

from nicolaides.glyphs import GLYPHS, HEART, glyph_for, supported_characters, unsupported_characters


def test_font_covers_the_promised_set():
    for char in string.ascii_uppercase + string.digits + ".,!?'-: " + HEART:
        assert char in GLYPHS, char


def test_lowercase_maps_to_uppercase():
    assert glyph_for("a") is GLYPHS["A"]


def test_unsupported_characters_in_order_without_duplicates():
    assert unsupported_characters("Привет, Hi! ЖЖ") == ["П", "р", "и", "в", "е", "т", "Ж"]
    assert unsupported_characters("Still\nhere...") == []


def test_glyph_for_unknown_raises():
    with pytest.raises(ValueError, match="U\\+0416"):
        glyph_for("Ж")


def test_heart_is_filled_and_letters_are_not():
    assert GLYPHS[HEART].filled
    assert not GLYPHS["A"].filled


def test_glyph_strokes_are_well_formed():
    for char, glyph in GLYPHS.items():
        assert glyph.width > 0, char
        for stroke in glyph.strokes:
            assert stroke.kind in ("line", "smooth", "dot"), char
            assert len(stroke.points) >= 2, char


def test_supported_characters_lists_all():
    assert set(supported_characters()) == set(GLYPHS)
