import re
import xml.etree.ElementTree as ET

from nicolaides.base_types import InkPath, SubjectInk
from nicolaides.style import apply_overrides, load_style
from nicolaides.svg_document import num, svg_document

NS = "{http://www.w3.org/2000/svg}"


def subjects() -> tuple[SubjectInk, ...]:
    square = InkPath(((0, 0), (10, 0), (10, 10), (0, 10)), "#111")
    white = InkPath(((1, 1), (5, 1), (5, 5)), "#fff", 0.5)
    return (
        SubjectInk(id="frame", kind="frame", paths=(square,), lines=1),
        SubjectInk(id="dog", kind="drawing", paths=(white, square), lines=1),
    )


def test_structure_and_order():
    style = load_style("brush-manga")
    svg = svg_document(subjects(), (300, 200), style)
    root = ET.fromstring(svg)
    assert root.get("width") == "300" and root.get("viewBox") == "0 0 300 200"
    paper = root.find(f"{NS}rect")
    assert paper.get("fill") == style.palette.paper
    groups = root.findall(f".//{NS}g[@data-subject]")
    assert [g.get("data-subject") for g in groups] == ["frame", "dog"]
    assert [g.get("data-kind") for g in groups] == ["frame", "drawing"]
    assert all(g.get("data-lines") == "1" for g in groups)
    dog_paths = groups[1].findall(f"{NS}path")
    assert dog_paths[0].get("fill-opacity") == "0.5"
    assert dog_paths[1].get("fill-opacity") is None


def test_filter_follows_texture():
    style = apply_overrides(
        load_style("brush-manga"),
        {"texture.ink_edge_roughness": 3.5, "texture.ink_breakup": 0.0, "texture.paper_grain": 0.0},
    )
    svg = svg_document(subjects(), (100, 100), style)
    assert 'scale="3.5"' in svg
    assert "feComposite" not in svg  # no breakup mask
    assert 'filter="url(#paper)"' not in svg


def test_prototype_filter_values():
    style = apply_overrides(
        load_style("brush-manga"),
        {"texture.ink_edge_roughness": 2.2, "texture.ink_breakup": 0.05, "texture.paper_grain": 0.35},
    )
    svg = svg_document(subjects(), (100, 100), style)
    assert 'scale="2.2"' in svg
    assert re.search(r'values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  2.6 0 0 0 0.05"', svg)
    assert 'opacity="0.35"' in svg


def test_deterministic():
    style = load_style("blind-contour")
    assert svg_document(subjects(), (50, 50), style) == svg_document(subjects(), (50, 50), style)


def test_num():
    assert num(1.5) == "1.5"
    assert num(3.0) == "3"
    assert num(-0.001) == "0"
    assert num(2.345) == "2.35" or num(2.345) == "2.34"
