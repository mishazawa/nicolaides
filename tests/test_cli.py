from nicolaides.cli import main, parse_assignments


def test_render(tmp_path, small_scene_file, fake_png, capsys):
    out = tmp_path / "x.png"
    code = main(["render", str(small_scene_file), "--style", "blind-contour", "--seed", "5",
                 "-o", str(out), "--set", "line.blind.drift=2.5", "--set", "background.kind=none"])
    assert code == 0
    printed = capsys.readouterr().out
    assert "style blind-contour, seed 5" in printed
    assert out.exists() and out.with_suffix(".svg").exists()


def test_render_bad_override(small_scene_file, fake_png, capsys):
    code = main(["render", str(small_scene_file), "--set", "line.stpe=2"])
    assert code == 1
    assert "did you mean" in capsys.readouterr().err


def test_parse_assignments():
    assert parse_assignments(["a.b=2", "c=none", "d=[1, 2]", 'e="x y"', "f=true"]) == {
        "a.b": 2, "c": "none", "d": [1, 2], "e": "x y", "f": True,
    }


def test_styles(capsys):
    assert main(["styles"]) == 0
    out = capsys.readouterr().out
    assert "blind-contour" in out and "brush-manga" in out


def test_style(capsys):
    assert main(["style", "brush-manga"]) == 0
    out = capsys.readouterr().out
    assert "Style:" in out and "--- TOML ---" in out and "[texture]" in out


def test_unknown_style(capsys):
    assert main(["style", "brush-mango"]) == 1
    assert 'did you mean "brush-manga"' in capsys.readouterr().err


def test_check_scene_and_style(small_scene_file, capsys):
    assert main(["check", str(small_scene_file)]) == 0
    assert "OK: scene" in capsys.readouterr().out
    assert main(["check", "src/nicolaides/styles/blind-contour.toml"]) == 0
    assert "OK: style" in capsys.readouterr().out


def test_check_bad_scene(tmp_path, capsys):
    bad = tmp_path / "bad.toml"
    bad.write_text('[[subjects]]\nid = "a"\nkind = "drawng"\n', encoding="utf-8")
    assert main(["check", str(bad)]) == 1
    assert "drawing" in capsys.readouterr().err


def test_scene_format(capsys):
    assert main(["scene-format"]) == 0
    assert "# Scene format" in capsys.readouterr().out
