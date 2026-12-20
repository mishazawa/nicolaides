import io
import json

from nicolaides.director_plugin import run


def call(request: dict, args=("draw",)) -> tuple[int, dict, str]:
    out = io.StringIO()
    code = run(list(args), io.StringIO(json.dumps(request)), out)
    text = out.getvalue()
    return code, json.loads(text.strip().splitlines()[-1]), text


def request(scene, out_dir, inputs=None, config=None) -> dict:
    return {
        "api": 1, "plugin": "nicolaides", "command": "draw",
        "inputs": {"scene": str(scene), **(inputs or {})},
        "config": {"default_style": "blind-contour", "write_svg": False, "chrome_bin": "", **(config or {})},
        "out_dir": str(out_dir),
    }


def test_draw(tmp_path, small_scene_file, fake_png):
    code, reply, text = call(request(small_scene_file, tmp_path / "o"))
    assert code == 0
    assert len(text.strip().splitlines()) == 1
    assert reply["outputs"] == {"image": "drawing.png"}
    assert "style brush-manga, seed 3" in reply["note"]
    assert (tmp_path / "o" / "drawing.png").read_bytes() == b"\x89PNG fake"
    assert not (tmp_path / "o" / "drawing.svg").exists()


def test_precedence_and_svg(tmp_path, small_scene_file, fake_png):
    req = request(small_scene_file, tmp_path, {"style": "blind-contour", "seed": 11.0},
                  {"write_svg": True, "chrome_bin": "/c"})
    code, reply, _ = call(req)
    assert code == 0
    assert reply["outputs"] == {"image": "drawing.png", "svg": "drawing.svg"}
    assert "style blind-contour, seed 11" in reply["note"]
    assert fake_png[-1]["chrome_bin"] == "/c"
    assert (tmp_path / "drawing.svg").read_text().startswith("<svg")


def test_style_file_wins(tmp_path, small_scene_file, fake_png):
    style_file = tmp_path / "mine.toml"
    style_file.write_text('[meta]\nid = "mine"\n', encoding="utf-8")
    req = request(small_scene_file, tmp_path, {"style": "blind-contour", "style_file": str(style_file)})
    code, reply, _ = call(req)
    assert code == 0 and "style mine" in reply["note"]


def test_default_style_from_config(tmp_path, small_scene_file, small_scene_text, fake_png):
    small_scene_file.write_text(small_scene_text.replace('style = "brush-manga"', ""), encoding="utf-8")
    code, reply, _ = call(request(small_scene_file, tmp_path))
    assert code == 0 and "style blind-contour" in reply["note"]


def test_errors(tmp_path, small_scene_file, small_scene_text, fake_png):
    small_scene_file.write_text(small_scene_text.replace("routes", "rotues"), encoding="utf-8")
    code, reply, _ = call(request(small_scene_file, tmp_path))
    assert code == 1 and "did you mean" in reply["error"]
    code, reply, _ = call(request(tmp_path / "missing.toml", tmp_path))
    assert code == 1 and "not found" in reply["error"]
    code, reply, _ = call(request(small_scene_file, tmp_path), args=("paint",))
    assert code == 1 and "unknown command" in reply["error"]


def test_bad_json(capsys):
    out = io.StringIO()
    assert run(["draw"], io.StringIO("{nope"), out) == 1
    assert "not JSON" in json.loads(out.getvalue())["error"]


def test_no_png_backend(tmp_path, small_scene_file, monkeypatch):
    from nicolaides import png

    for name in ("has_resvg_py", "has_resvg_cli", "has_playwright"):
        monkeypatch.setattr(png, name, lambda: False)
    code, reply, _ = call(request(small_scene_file, tmp_path))
    assert code == 1 and "no SVG->PNG renderer" in reply["error"]
