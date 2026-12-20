import pytest

SMALL_SCENE = """
style = "brush-manga"
seed = 3

[canvas]
size = [200, 150]

[[subjects]]
id = "frame"
kind = "frame"

[[subjects]]
id = "cat"
kind = "drawing"
routes = [
  {id = "head", part = "head", points = [[60, 40], [100, 30], [120, 70], [80, 90]]},
  {id = "eye", part = "eye", side = "right", spiral = {center = [90, 60], radius = 6}},
]

[[subjects]]
id = "ground"
kind = "shadow"
points = [[50, 120], [150, 120]]
width = 10
"""


@pytest.fixture
def small_scene_text() -> str:
    return SMALL_SCENE


@pytest.fixture
def small_scene_file(tmp_path, small_scene_text):
    path = tmp_path / "scene.toml"
    path.write_text(small_scene_text, encoding="utf-8")
    return path


@pytest.fixture
def fake_png(monkeypatch):
    """Replace the PNG renderer with a fast fake that records the calls."""
    calls: list[dict] = []

    def fake(svg: str, scale: float, *, chrome_bin=None) -> bytes:
        calls.append({"scale": scale, "chrome_bin": chrome_bin})
        return b"\x89PNG fake"

    monkeypatch.setattr("nicolaides.render.svg_to_png", fake)
    monkeypatch.setattr("nicolaides.mcp_server.svg_to_png", fake)
    return calls
